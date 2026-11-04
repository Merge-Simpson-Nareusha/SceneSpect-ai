"""GPU 서버에 업로드된 데이터셋에서 추출 → train 임계값 탐색 → test 1회 평가 → 보고서까지 한 번에 실행.

사용 (Python 3.8+):
  python -m pose_rules.pipeline --dataset /shared/violence-dataset --model /shared/models/yolo26m-pose.pt --out /shared/pose-run
데이터셋 구조: <dataset>/manifests/manifest.jsonl + manifest의 file_path가 가리키는 클립 (split: train/test, limit_case는 무시)
"""
import argparse
import json
from pathlib import Path

from .config import Config
from .evaluate import run as evaluate
from .tune import run as tune

SPLITS = ("train", "test")


def check_dataset(dataset):
    """manifest와 클립 존재, train/test 양 클래스 여부를 검사한다. 문제가 있으면 ValueError."""
    manifest = Path(dataset) / "manifests" / "manifest.jsonl"
    if not manifest.is_file():
        raise ValueError(f"manifest 없음: {manifest}")
    rows = [json.loads(l) for l in manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    errors = []
    for split in SPLITS:
        used = [r for r in rows if r["split"] == split]
        if {r["label"] for r in used} != {0, 1}:
            errors.append(f"{split}: 폭력/비폭력이 모두 있어야 함 (현재 label {sorted({r['label'] for r in used})})")
        errors += [f"클립 없음: {r['file_path']}" for r in used if not (Path(dataset) / r["file_path"]).is_file()]
    if errors:
        raise ValueError("\n".join(errors))
    return manifest


def limit_gpu(device, fraction):
    """프로세스당 VRAM 사용을 전체의 fraction 이하로 제한. GPU가 없으면 아무것도 하지 않는다."""
    import torch

    if torch.cuda.is_available() and str(device).split(":")[-1].isdigit():
        torch.cuda.set_per_process_memory_fraction(fraction, int(str(device).split(":")[-1]))


def report(tune_result, test_result, path):
    m, d, b = test_result["metrics"], tune_result["default"]["metrics"], tune_result["best"]["metrics"]
    cm = m["confusion_matrix"]
    lines = [
        "# YOLO26 pose 규칙 기반 분류 결과",
        "",
        f"- 튜닝: train {tune_result['n_clips']}클립 / 평가: test {m['n']}클립 (test는 1회만 평가)",
        f"- 선택 임계값: {tune_result['best']['config']}",
        f"- train F1: 기본값 {d['f1']:.2f} → 선택값 {b['f1']:.2f}",
        "",
        "| 지표 | test |", "|---|---|",
        f"| accuracy | {m['accuracy']:.3f} |", f"| precision | {m['precision']:.3f} |",
        f"| recall | {m['recall']:.3f} |", f"| F1 | {m['f1']:.3f} |",
        f"| ROC-AUC | {m['roc_auc'] if m['roc_auc'] is None else round(m['roc_auc'], 3)} |",
        f"| confusion (tp/fp/fn/tn) | {cm['tp']}/{cm['fp']}/{cm['fn']}/{cm['tn']} |",
        "",
        "## 클립별", "| clip | label | score | pred |", "|---|---|---|---|",
    ]
    lines += [f"| {c['clip_id']} | {c['label']} | {c['score']:.2f} | {c['pred']} |" for c in test_result["clips"]]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(dataset, model, out, device="0", gpu_fraction=0.5, force=False):
    out = Path(out)
    result_path = out / "RESULT-test.json"
    if result_path.exists() and not force:  # test는 1회만 평가한다
        raise FileExistsError(f"{result_path} 이미 존재. 재평가는 --force (test 재사용 사실을 기록할 것)")
    manifest = check_dataset(dataset)
    out.mkdir(parents=True, exist_ok=True)
    # CONSTRAINT: 공유 GPU라 프로세스 VRAM을 절반(기본 0.5)으로 제한한다.
    limit_gpu(device, gpu_fraction)
    cache = out / "pose_cache"
    # CONTRACT: 임계값은 train에서만 고르고 test는 선택 후 1회만 평가한다.
    tuned = tune(manifest, model, cache, out / "TUNE-train.json", "train", Config(), device)
    cfg = Config(**tuned["best"]["config"])
    tested = evaluate(manifest, model, result_path, ("test",), cfg, cache, device)
    report(tuned, tested, out / "REPORT.md")
    return tuned, tested


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="0")
    ap.add_argument("--gpu-fraction", type=float, default=0.5)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    t, e = run(a.dataset, a.model, a.out, a.device, a.gpu_fraction, a.force)
    print(json.dumps(e["metrics"], ensure_ascii=False, indent=2))
