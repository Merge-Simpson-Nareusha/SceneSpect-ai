"""한국어 화면 자막 교정과 수정 제안 검증."""
from dataclasses import asdict
from difflib import SequenceMatcher
from pathlib import Path
import os
import re
import unicodedata

from .config import SpellcheckConfig


class CheckUnavailable(RuntimeError):
    """입력을 잘라내거나 정상 처리하지 않고 검수 불가 상태로 남긴다."""


def find_changes(original, suggested):
    """Python 문자열 인덱스 [start:end]로 원문과 제안의 차이를 반환한다."""
    changes = []
    for operation, start, end, target_start, target_end in SequenceMatcher(
        None, original, suggested, autojunk=False
    ).get_opcodes():
        if operation == "equal":
            continue
        before, after = original[start:end], suggested[target_start:target_end]
        if not (before + after).strip():
            kind = "spacing"
        elif all(c.isspace() or unicodedata.category(c).startswith("P") for c in before + after):
            kind = "punctuation"
        else:
            kind = "spelling"
        changes.append(dict(start=start, end=end, original=before, replacement=after, type=kind))
    return changes


def spelling_suggestion(original, model_output):
    """모델이 임의로 덧붙이는 문장부호는 제외하고 철자·띄어쓰기 제안만 남긴다."""
    changes = [c for c in find_changes(original, model_output) if c["type"] != "punctuation"]
    suggestion = original
    for change in reversed(changes):
        suggestion = suggestion[:change["start"]] + change["replacement"] + suggestion[change["end"]:]
    return suggestion


def has_suggestion(row):
    return bool(row["changes"]) and row["status"] == "suggestion"


def drops_word(original, changes):
    """단어 전체를 지우는 제안은 철자 수정 목록에서 보류한다."""
    deletions = [change for change in changes
                 if change["type"] == "spelling" and not change["replacement"].strip()]
    return any(change["start"] <= word.start() and word.end() <= change["end"]
               for word in re.finditer(r"\b[^\W_]{2,}\b", original) for change in deletions)


def adjacent_spacing_evidence(segments, index, row):
    """가까운 OCR 구간에 공백만 다른 수정안이 이미 기록되었는지 확인한다."""
    changes = row["changes"]
    if not changes or any(
        (change["original"] + change["replacement"]).strip(" \t") for change in changes
    ):
        return []
    neighbors = segments[max(0, index - 1):index] + segments[index + 1:index + 2]
    return [
        {"start": other["start"], "end": other["end"], "text": other["text"]}
        for other in neighbors
        if other["text"] == row["suggested_text"]
        # 다음 프레임을 고르는 과정에서 생기는 작은 경계 차이를 허용한다.
        and max(other["start"] - row["end"], row["start"] - other["end"]) <= .05
    ]


class KoreanSpellChecker:
    def __init__(self, config=None, cache_dir=None):
        self.config = config or SpellcheckConfig()
        self.cache_dir = Path(cache_dir or Path(__file__).resolve().parent / ".cache" / "spellcheck")
        self.model = self.tokenizer = None
        self._cache = {}
        self.metadata = {"provider": "et5", "model": self.config.model,
                         "revision": self.config.revision, "device": "cpu",
                         "config": asdict(self.config)}

    def _load(self):
        if self.model is not None:
            return
        os.environ.setdefault("HF_XET_CACHE", str(self.cache_dir / "xet"))
        import torch
        from huggingface_hub import try_to_load_from_cache
        from transformers import T5ForConditionalGeneration, T5Tokenizer

        torch.set_num_threads(self.config.cpu_threads)
        options = dict(revision=self.config.revision, cache_dir=str(self.cache_dir))
        cached = all(isinstance(try_to_load_from_cache(
            self.config.model, name, **options), str) for name in
            ("config.json", "pytorch_model.bin", "spiece.model", "tokenizer_config.json", "special_tokens_map.json"))
        options["local_files_only"] = cached
        print("맞춤법 교정 모델 준비: ET5 / CPU / 최초 실행 약 1.3GB 다운로드", flush=True)
        self.tokenizer = T5Tokenizer.from_pretrained(self.config.model, legacy=True, **options)
        self.model = T5ForConditionalGeneration.from_pretrained(
            self.config.model, weights_only=True, use_safetensors=False, **options
        ).to("cpu").eval()

    def correct(self, text):
        if text in self._cache:
            return self._cache[text]
        import torch

        self._load()
        # 모델 카드의 학습용 prefix를 사용한다. 범용 LLM 프롬프트 호출이 아니다.
        encoded = self.tokenizer("맞춤법을 고쳐주세요: " + text, return_tensors="pt", truncation=False)
        if encoded.input_ids.shape[1] > self.config.max_input_tokens:
            raise CheckUnavailable("자막이 교정 모델의 입력 제한을 넘어 검수하지 않았습니다.")
        if bool((encoded.input_ids == self.tokenizer.unk_token_id).any()):
            raise CheckUnavailable("모델이 읽지 못하는 문자가 있어 원문 확인이 필요합니다.")
        with torch.inference_mode():
            output = self.model.generate(
                **encoded, max_new_tokens=self.config.max_new_tokens,
                num_beams=5, do_sample=False, early_stopping=True,
            )[0]
        if int(output[-1]) != self.tokenizer.eos_token_id:
            raise CheckUnavailable("교정 문장 생성이 끝나지 않아 결과를 제시하지 않았습니다.")
        suggestion = self.tokenizer.decode(output, skip_special_tokens=True).strip()
        if not suggestion:
            raise CheckUnavailable("교정 모델이 빈 결과를 반환했습니다.")
        self._cache[text] = suggestion
        return suggestion


def proofread_segments(segments, correct, on_result=None):
    """OCR 원문·시간을 보존한다. 제안이 없다는 것을 맞춤법 정답으로 확정하지 않는다.

    correct는 입력 문자열에 대한 교정 제안 문자열을 반환하는 함수다.
    여러 줄 자막은 줄마다 검사하며 개행과 빈 줄을 그대로 보존한다.
    """
    results = []
    for index, segment in enumerate(segments):
        original = segment["text"]
        row = dict(start=segment["start"], end=segment["end"], text=original,
                   suggested_text=None, changes=[], status="not_checked",
                   review_required=True, reason="", ocr_confidence=segment.get("ocr_confidence"),
                   model_suggestion=None)
        if not re.search(r"[가-힣ㄱ-ㅎㅏ-ㅣ]", original):
            row["reason"] = "한국어 검수 대상이 없어 검사하지 않았습니다."
        else:
            try:
                lines = []
                for line in re.split(r"(\r\n|\n|\r)", original):
                    if re.search(r"[가-힣ㄱ-ㅎㅏ-ㅣ]", line):
                        corrected = correct(line)
                        if not isinstance(corrected, str) or not corrected.strip():
                            raise CheckUnavailable("교정 결과가 비어 있거나 문자열이 아닙니다.")
                        lines.append(corrected)
                    else:
                        lines.append(line)
                model_suggestion = "".join(lines)
                suggestion = spelling_suggestion(original, model_suggestion)
                changes = find_changes(original, suggestion)
                row.update(suggested_text=suggestion, changes=changes, model_suggestion=model_suggestion)
                if changes:
                    requires_review = (drops_word(original, changes)
                                       or SequenceMatcher(None, original, suggestion, autojunk=False).ratio() < .6)
                    row.update(status="review_required" if requires_review else "suggestion",
                               reason=("단어를 통째로 삭제하거나 변경 범위가 커서 수정 목록에서 보류했습니다." if requires_review else
                                       "오탈자 의심 부분입니다. 실제 화면 자막과 대조하세요. OCR 오인식도 포함됩니다."))
                else:
                    row.update(status="no_suggestion", review_required=False,
                               reason="모델의 수정 제안이 없습니다. 맞춤법이 모두 정확하다는 판정은 아닙니다.")
                if row["ocr_confidence"] is not None and row["ocr_confidence"] < .6:
                    row.update(review_required=True,
                               reason=row["reason"] + " OCR 신뢰도가 낮아 화면 확인이 필요합니다.")
            except CheckUnavailable as error:
                row.update(status="not_checked", reason=str(error))
        evidence = adjacent_spacing_evidence(segments, index, row)
        if evidence:
            row.update(status="spacing_uncertain", review_required=True, spacing_evidence=evidence,
                       reason="인접 구간에서 수정안과 같은 띄어쓰기가 이미 읽혔습니다. 실제 화면을 확인하세요.")
        results.append(row)
        if on_result:
            on_result(row)
    return results


def proofread_result(result, checker=None, on_result=None):
    """기존 OCR 결과를 덮어쓰지 않고 proofreading 필드를 추가한다."""
    checker = checker or KoreanSpellChecker()
    rows = proofread_segments(result["segments"], checker.correct, on_result)
    return {**result, "proofreading": rows,
            "spellcheck": {"status": "partial" if any(r["status"] == "not_checked" for r in rows) else "completed",
                           **checker.metadata, "auto_apply": False,
                           "summary": {"total": len(rows),
                                       "suggestions": sum(has_suggestion(r) for r in rows),
                                       "held_rewrites": sum(r["status"] == "review_required" for r in rows),
                                       "spacing_uncertain": sum(r["status"] == "spacing_uncertain" for r in rows),
                                       "not_checked": sum(r["status"] == "not_checked" for r in rows)}}}
