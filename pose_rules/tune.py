"""임계값 격자 탐색. 튜닝 split(train)에서만 선택하고, 평가 split(test)은 선택 후 1회만 평가한다.
사용: python -m pose_rules.tune MANIFEST MODEL CACHE_DIR OUT.json   (tune=train, 평가는 별도 evaluate)"""
import itertools
import json
import sys
from dataclasses import replace
from pathlib import Path

from .cache import load_or_extract
from .classify import score_clip
from .config import Config
from .evaluate import metrics

# CONTRACT: 4축 3단계 = 81개 조합이며 tau는 격자에 없다.
GRID = {  # 초기값을 가운데에 둔 3단계. ponytail: 격자 상수, 데이터가 늘면 넓힌다
    "theta_d": (0.4, 0.6, 0.9),
    "theta_v": (1.0, 1.5, 2.5),
    "theta_r": (0.5, 0.8, 1.2),
    "theta_p": (0.2, 0.3, 0.5),
}


def sweep(clips, base: Config = Config(), grid=GRID):
    """clips: [(label, frames, dt)]. 반환: [(F1, recall, Config, metrics)] — F1 → recall 순 내림차순."""
    out = []
    for values in itertools.product(*grid.values()):
        cfg = replace(base, **dict(zip(grid, values)))
        scores = [score_clip(f, dt, cfg)[0] for _, f, dt in clips]
        m = metrics([c[0] for c in clips], scores, cfg)
        out.append((m["f1"], m["recall"], cfg, m))
    return sorted(out, key=lambda x: (x[0], x[1]), reverse=True)


def run(manifest, model, cache_dir, out, split="train", base: Config = Config(), device=None):
    root = Path(manifest).parent.parent
    rows = [r for r in map(json.loads, Path(manifest).read_text().splitlines()) if r["split"] == split]
    clips = [(r["label"], *load_or_extract(root / r["file_path"], model, cache_dir, base.target_fps, device)) for r in rows]
    ranked = sweep(clips, base)
    best = ranked[0]
    default = next(x for x in ranked if x[2] == base)
    result = {"tune_split": split, "n_clips": len(clips), "default": {"config": vars(default[2]), "metrics": default[3]},
              "best": {"config": vars(best[2]), "metrics": best[3]},
              "top5": [{"config": vars(c), "f1": f, "recall": r} for f, r, c, _ in ranked[:5]]}
    Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    run(*sys.argv[1:5])
