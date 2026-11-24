import json, numpy as np, torch
from common import *
from fusion import visual as v
torch.set_num_threads(2)
model = v.load_model(CKPT, "cpu")
r = v.score_windows(model, VIDEO, [{"shot_id": "S0001", "start_ms": 0, "end_ms": 300033}], "cpu")[0]
mine = np.array(r["subclip_scores"]); base = np.array(json.load(open(BASE))["windows"][0]["subclip_scores"])
d = np.abs(mine - base)
out = {"n": len(base), "n_mine": len(mine), "pearson": float(np.corrcoef(mine, base)[0, 1]), "mae": float(d.mean()),
       "max_abs": float(d.max()), "shot_score_mine": r["score"], "shot_score_base": json.load(open(BASE))["windows"][0]["score"],
       "ckpt_sha256": sha256(CKPT), "torch": torch.__version__}
print(out); json.dump(out, open(f"{OUT}/fp32-repro-vs-baseline.json", "w"), indent=1)
