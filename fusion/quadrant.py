"""숏을 영상×음향 4케이스(C1~C4)로 나눈다. 모델은 다시 돌리지 않고 fusion.run 결과 JSON만 읽는다.
python -m fusion.quadrant payload.json   (run_probe가 만든 payload를 표로 본다)"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from .evidence import AUDIO_THRESHOLD, overlap_ms


def assign_cases(result, threshold=None, audio_threshold=None):
    """C1 영상O·음향O, C2 영상O·음향X, C3 영상X·음향O, C4 둘 다 X, C0 음향 미실행, decode_failed 영상 점수 없음.
    기준은 build_events와 같다: 영상 score >= threshold, 숏 안 패치 score >= audio_threshold."""
    s = result["settings"]
    thr = s["threshold"] if threshold is None else threshold
    athr = s.get("audio_threshold", AUDIO_THRESHOLD) if audio_threshold is None else audio_threshold
    audio_ran = bool(s.get("yamnet") and s.get("audio_track"))  # ASSUMPTION: --skip-audio는 settings에 안 남아 이 둘로 추정
    out = []
    for w in result["windows"]:
        hit = [p for p in result["audio_patches"] if p["score"] >= athr and overlap_ms(w, p) > 0]
        best = max((p["score"] for p in result["audio_patches"] if overlap_ms(w, p) > 0), default=None)
        if w["score"] is None:
            case = "decode_failed"
        elif not audio_ran:
            case = "C0"
        else:
            case = ("C1" if hit else "C2") if w["score"] >= thr else ("C3" if hit else "C4")
        out.append({"shot_id": w["shot_id"], "start_ms": w["start_ms"], "end_ms": w["end_ms"],
                    "case": case, "visual_score": w["score"], "audio_best_score": best,
                    "audio_labels": sorted({p["label"] for p in hit})})
    return out


def build_payload(paths, categories=None):
    """{클립ID: 결과 JSON 경로} → 한 파일로 내려받을 payload. sha256은 원본 JSON 바이트의 해시다."""
    categories = categories or {}
    clips = []
    for cid, path in sorted(paths.items()):
        raw = Path(path).read_bytes()
        result = json.loads(raw)
        clips.append({"clip_id": cid, "category": categories.get(cid), "sha256": hashlib.sha256(raw).hexdigest(),
                      "cases": assign_cases(result), "result": result})
    counts = Counter(c["case"] for clip in clips for c in clip["cases"])
    return {"counts": dict(sorted(counts.items())), "clips": clips}


def _print(payload):
    print("counts:", payload["counts"])
    for clip in payload["clips"]:
        print(f"\n{clip['clip_id']} ({clip['category']}) sha256={clip['sha256'][:12]}")
        for c in clip["cases"]:
            v = "None" if c["visual_score"] is None else f"{c['visual_score']:.3f}"
            a = "-" if c["audio_best_score"] is None else f"{c['audio_best_score']:.3f}"
            print(f"  {c['shot_id']} {c['start_ms']:>6}-{c['end_ms']:<6} {c['case']:<13} V={v} A={a} {','.join(c['audio_labels'])}")


if __name__ == "__main__":
    _print(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
