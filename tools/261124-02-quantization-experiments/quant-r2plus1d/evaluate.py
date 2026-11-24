"""FP32(torch) 대비 후보 onnx들의 서브클립 점수 변화. 시간은 기록하지 않는다."""
import json, time, subprocess, numpy as np, torch, onnxruntime as ort
from common import *
from fusion import visual as v
torch.set_num_threads(2)
CANDS = {"onnx-fp32": "r2plus1d18-fp32.onnx", "onnx-int8-dynamic": "r2plus1d18-dynamic.onnx", "onnx-int8-static-qdq-pc": "r2plus1d18-static-pc.onnx"}
so = ort.SessionOptions(); so.intra_op_num_threads = 2
sess = {k: ort.InferenceSession(f"{MODELS}/{f}", so, providers=["CPUExecutionProvider"]) for k, f in CANDS.items()}
model = v.load_model(CKPT, "cpu")
W = dense_windows(); official = {tuple(w) for w in official_windows()[0]}
S = {"fp32": []}; S.update({k: [] for k in CANDS})
for x in clips(W):
    with torch.no_grad(): S["fp32"].append(round(torch.softmax(model(x), 1)[0, 1].item(), 4))
    for k, s in sess.items():
        lg = s.run(None, {"clip": x.numpy()})[0]
        e = np.exp(lg - lg.max()); S[k].append(round(float(e[0, 1] / e.sum()), 4))
S = {k: np.array(a) for k, a in S.items()}
isoff = np.array([tuple(w) in official for w in W])
np.savez(f"{OUT}/subclip_scores.npz", starts=np.array([w[0] for w in W]), official=isoff, **S)

def stats(a, b, rng):
    d = np.abs(a - b); f = (a >= .5) != (b >= .5)
    def pe(i): return np.corrcoef(a[i], b[i])[0, 1] if a[i].std() and b[i].std() else float("nan")
    ix = np.arange(len(a)); bp, bm = [], []
    for _ in range(1000):
        i = rng.choice(ix, len(ix)); bp.append(pe(i)); bm.append(np.abs(a[i] - b[i]).mean())
    return {"n": len(a), "subclip_pearson": float(pe(ix)), "subclip_mae": float(d.mean()), "p95_abs_delta": float(np.percentile(d, 95)),
            "max_abs_delta": float(d.max()), "flip_at_0.5": int(f.sum()), "flip_rate": float(f.mean()),
            "pearson_boot95_lo": float(np.nanpercentile(bp, 2.5)), "pearson_boot95_hi": float(np.nanpercentile(bp, 97.5)),
            "mae_boot95_lo": float(np.percentile(bm, 2.5)), "mae_boot95_hi": float(np.percentile(bm, 97.5)),
            "shot_max_fp32": float(a.max()), "shot_max_cand": float(b.max())}

def verdict(m):  # 제안값(사용자 확정 전)
    ok = m["subclip_pearson"] >= .99 and m["flip_rate"] <= .01 and m["subclip_mae"] <= .02
    return "통과(제안값 기준)" if ok else "탈락(제안값 기준)"

fp = json.load(open(BASE)); load1 = os.getloadavg()[0]
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
br = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
for run_k, k in enumerate(CANDS, 1):
    rng = np.random.default_rng(42)
    acc = {"primary_dense_886": stats(S["fp32"], S[k], rng), "official_57": stats(S["fp32"][isoff], S[k][isoff], np.random.default_rng(42))}
    p = acc["primary_dense_886"]
    res = {"exp_id": "B1.1", "module": "video_score", "variant": k, "run": 1, "input": "pilot-5min", "cpu_limit": 2, "env": "local-arm64",
           "env_fingerprint": {"git_head": head, "branch": br, "host_load_1m": load1, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                               "lib_versions": {"torch": torch.__version__, "onnxruntime": ort.__version__}, "thread_env": {"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"}, "measure_lock_held": False},
           "metrics": {"model_file_mib": os.path.getsize(f"{MODELS}/{CANDS[k]}") / 2**20, "model_sha256": sha256(f"{MODELS}/{CANDS[k]}")},
           "accuracy": {**{kk: vv for kk, vv in p.items()}, "official_57": acc["official_57"], "verdict_proposed": verdict(p)},
           "notes": "정확도 전용(시간 지표 없음). 기준=같은 환경 torch FP32. primary=10프레임 간격 슬라이딩 윈도 886개(공식 57개 서브클립 포함), 윈도가 겹쳐 부트스트랩 구간은 낙관적. 판정은 제안값(상관>=0.99, 뒤집힘<=1%, MAE<=0.02), 사용자 확정 전. 레이블 없어 AUC/recall 미적용. 보정=calib-list.txt 200개만."}
    json.dump(res, open(f"{OUT}/B1.1-{k}-run1.json", "w"), indent=1, ensure_ascii=False)
    print(k, {a: round(b, 4) if isinstance(b, float) else b for a, b in p.items() if "boot" not in a}, res["accuracy"]["verdict_proposed"])
