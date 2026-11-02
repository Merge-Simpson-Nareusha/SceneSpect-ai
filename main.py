import argparse
import json
from pathlib import Path

from config import GROUND_TRUTH_TIMESTAMPS, MATCH_TOLERANCE
from detector import detect_scene_changes
from evaluator import evaluate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", help="로컬 영상 파일 경로")
    parser.add_argument("-o", "--output", help="결과 JSON 저장 경로")
    parser.add_argument("--gt", type=float, nargs="*", help="정답 전환 시점(초)")
    args = parser.parse_args()

    result = detect_scene_changes(args.video)

    ground_truth = args.gt if args.gt is not None else GROUND_TRUTH_TIMESTAMPS
    if ground_truth:
        result["evaluation"] = evaluate(result["cuts"], ground_truth, MATCH_TOLERANCE)

    text = json.dumps(result, ensure_ascii=False, indent=2)

    if args.output:
        out = Path(args.output).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
