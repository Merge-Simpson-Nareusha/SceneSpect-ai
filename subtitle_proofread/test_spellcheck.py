"""모델을 가짜 객체로 대체해 원문·차이 위치·오류 상태·저장 계약을 검증한다."""
import copy
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .api import load_subtitles, proofread_video
from .spellcheck import CheckUnavailable, find_changes, proofread_segments, spelling_suggestion
from .subtitle_export import describe_changes, review_rows, save_result


def segment(text, **extra):
    return dict(start=3.2, end=5.8, text=text, **extra)


class SpellcheckTests(unittest.TestCase):
    def test_character_offsets_reproduce_suggestion(self):
        original, suggested = "너무 조아요", "너무 좋아요"
        changes = find_changes(original, suggested)
        self.assertEqual(changes, [dict(start=3, end=4, original="조", replacement="좋", type="spelling")])
        rebuilt = original
        for change in reversed(changes):
            self.assertEqual(original[change["start"]:change["end"]], change["original"])
            rebuilt = rebuilt[:change["start"]] + change["replacement"] + rebuilt[change["end"]:]
        self.assertEqual(rebuilt, suggested)

    def test_spacing_is_a_suggestion(self):
        row = proofread_segments([segment("할수 있어")], lambda _: "할 수 있어")[0]
        self.assertEqual(row["changes"][0]["type"], "spacing")
        self.assertTrue(row["review_required"])

    def test_adjacent_ocr_spacing_variant_is_kept_in_json_not_csv(self):
        segments = [
            dict(start=0, end=.5, text="고등학교때"),
            dict(start=.51, end=1, text="고등학교 때"),
            dict(start=4, end=5, text="고등학교때"),
        ]
        rows = proofread_segments(segments, lambda _: "고등학교 때")
        self.assertEqual([row["status"] for row in rows],
                         ["spacing_uncertain", "no_suggestion", "suggestion"])
        self.assertEqual(rows[0]["spacing_evidence"], [segments[1]])
        self.assertEqual(rows[0]["text"], "고등학교때")
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            save_result({"segments": segments, "proofreading": rows}, directory)
            with (directory / "proofreading.csv").open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 1)
            stored = load_subtitles(directory / "subtitles.json")
            self.assertEqual(stored["proofreading"], rows)

    def test_generated_punctuation_is_ignored_original_punctuation_stays(self):
        self.assertEqual(spelling_suggestion("안녕하세요", "안녕하세요?."), "안녕하세요")
        self.assertEqual(spelling_suggestion("조아요!", "좋아요."), "좋아요!")

    def test_multiline_and_source_are_preserved(self):
        source = [segment("조아요\n\nTEST 123\n갈께요")]
        before = copy.deepcopy(source)
        outputs = {"조아요": "좋아요.", "갈께요": "갈게요."}
        row = proofread_segments(source, outputs.__getitem__)[0]
        self.assertEqual(source, before)
        self.assertEqual(row["suggested_text"], "좋아요\n\nTEST 123\n갈게요")
        self.assertEqual((row["start"], row["end"]), (3.2, 5.8))

    def test_non_korean_is_not_falsely_checked(self):
        def should_not_call(_):
            self.fail("한국어 없는 자막에 모델을 호출함")
        row = proofread_segments([segment("TEST 123")], should_not_call)[0]
        self.assertEqual(row["status"], "not_checked")
        self.assertIsNone(row["suggested_text"])

    def test_unavailable_is_not_a_normal_result(self):
        def fail(_):
            raise CheckUnavailable("입력 제한")
        row = proofread_segments([segment("자막 원문")], fail)[0]
        self.assertEqual(row["status"], "not_checked")
        self.assertTrue(row["review_required"])

    def test_empty_model_output_is_not_a_normal_result(self):
        row = proofread_segments([segment("자막")], lambda _: "")[0]
        self.assertEqual(row["status"], "not_checked")

    def test_low_confidence_still_needs_review_without_edit(self):
        row = proofread_segments([segment("안녕", ocr_confidence=.4)], lambda text: text)[0]
        self.assertEqual(row["status"], "no_suggestion")
        self.assertTrue(row["review_required"])

    def test_large_rewrite_is_flagged(self):
        row = proofread_segments([segment("좋아요")], lambda _: "오늘은 다른 내용입니다")[0]
        self.assertEqual(row["status"], "review_required")

    def test_same_adjacent_caption_and_proposal_print_once(self):
        text = "오늘은 날씨가 조아요"
        segments = [
            dict(start=39.512, end=40.502, text=text),
            dict(start=40.510, end=41.010, text="오늘은 날씨가조아요"),
            dict(start=41.018, end=42.008, text=text),
            dict(start=45, end=46, text=text),
        ]
        raw = proofread_segments(segments, lambda value: value.replace("조아요", "좋아요"))
        merged = review_rows(raw)
        self.assertEqual([(row["start"], row["end"]) for row in merged],
                         [(39.512, 42.008), (45, 46)])
        self.assertEqual(merged[0]["text"], text)
        self.assertEqual(describe_changes(merged[0]["changes"]), "'조' → '좋'")
        self.assertEqual(raw[0]["end"], 40.502)

    def test_word_deletion_is_retained_but_not_shown_as_typo(self):
        text = "고려대. 한양대. 경희대 같은"
        rows = proofread_segments([segment(text)], lambda _: "고려대.")
        self.assertEqual(rows[0]["status"], "review_required")
        self.assertEqual(rows[0]["text"], text)
        self.assertEqual(rows[0]["suggested_text"], "고려대.")
        self.assertEqual(review_rows(rows), [])

        # 문장이 길면 단어가 빠져도 문자열 유사도는 높을 수 있다.
        text = "오늘은 임시 안내 사항을 먼저 자세하게 알려드립니다"
        rows = proofread_segments([segment(text)], lambda value: value.replace("임시 ", ""))
        self.assertEqual(rows[0]["status"], "review_required")
        self.assertEqual(review_rows(rows), [])

    def test_json_csv_roundtrip_and_newlines(self):
        segments = [
            segment('너무 "조아요"\nTEST'),
            dict(start=6, end=7, text="안녕하세요"),
            dict(start=7, end=8, text="TEST"),
        ]
        rows = proofread_segments(segments, lambda text: text.replace("조아요", "좋아요"))
        result = {"segments": segments, "proofreading": rows}
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            save_result(result, directory)
            loaded = load_subtitles(directory / "subtitles.json")
            self.assertEqual(loaded, result)
            with (directory / "proofreading.csv").open(encoding="utf-8-sig", newline="") as stream:
                csv_rows = list(csv.reader(stream))
            self.assertEqual(len(csv_rows), 2)
            self.assertEqual(csv_rows[1][2], result["segments"][0]["text"])

    def test_failed_model_keeps_ocr_output_and_failure_state(self):
        source = {"segments": [segment("오타 원문")]}
        with tempfile.TemporaryDirectory() as temp, patch(
            "subtitle_proofread.api.extract_subtitles", return_value=source
        ), patch("subtitle_proofread.api.proofread_result", side_effect=RuntimeError("모델 오류")):
            with self.assertRaises(RuntimeError):
                proofread_video("unused.mp4", temp)
            saved = json.loads((Path(temp) / "subtitles.json").read_text())
            self.assertEqual(saved["segments"][0]["text"], "오타 원문")
            self.assertEqual(saved["spellcheck"]["status"], "failed")
            self.assertEqual(saved["proofreading"], [])

    def test_invalid_json_times_are_rejected(self):
        for bad in (dict(start=2, end=1, text="자막"), dict(start=float("nan"), end=2, text="자막")):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "invalid.json"
                path.write_text(json.dumps({"segments": [bad]}))
                with self.assertRaises(ValueError):
                    load_subtitles(path)


if __name__ == "__main__":
    unittest.main()
