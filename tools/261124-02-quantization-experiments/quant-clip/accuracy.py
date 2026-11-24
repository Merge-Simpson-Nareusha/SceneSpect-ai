"""FP32 vs ONNX int8 CLIP 정확도 (장면 분할 경로). shot_split 코드는 import만 하고 _embed_batch만 monkeypatch.
사용: python accuracy.py <input-name> <video> [variants...]"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path
os.environ["HF_HUB_OFFLINE"] = "1"
ROOT = str(Path(__file__).resolve().parents[3])
sys.path.insert(0, ROOT)
import numpy as np, torch, onnxruntime as ort, onnx, cv2
from transformers import CLIPModel, CLIPProcessor
from shot_split import detector as D
from shot_split.config import MODEL_NAME

name, video = sys.argv[1], sys.argv[2]
MD = json.load(open(f"{ROOT}/runs/quantization/clip/models.json"))
variants = sys.argv[3:] or ["dyn-int8-matmul", "dyn-int8-matmul-pc"]
proc = CLIPProcessor.from_pretrained(MODEL_NAME)
model = CLIPModel.from_pretrained(MODEL_NAME).eval()
sess = {}
for v in variants:
    so = ort.SessionOptions(); so.intra_op_num_threads = 2
    sess[v] = ort.InferenceSession(MD[v]["path"], so, providers=["CPUExecutionProvider"])
orig_embed = D._embed_batch
rec = {"fp32": [], **{v: [] for v in variants}}
mode = {"v": "record"}; pos = {"i": 0}

def l2(a): return torch.nn.functional.normalize(torch.from_numpy(np.asarray(a)).float(), p=2, dim=-1)
def patched(images, m, p, dev):
    if mode["v"] == "record":
        e = orig_embed(images, model, proc, "cpu")
        rec["fp32"].append(e)
        px = proc(images=images, return_tensors="np")["pixel_values"]
        for v in variants: rec[v].append(l2(sess[v].run(None, {"pixel_values": px})[0]))
        return e
    i = pos["i"]; pos["i"] += 1
    return rec[mode["v"]][i]
D._embed_batch = patched

def run(v):
    mode["v"] = v; pos["i"] = 0
    cand, dur, fps = D.detect_video_changes(video, model, proc, "cpu")
    coarse = D.merge_nearby_candidates(cand)
    fin = D.refine_candidates(coarse, video, fps, dur)
    return [c["timestamp"] for c in fin], dur, len(cand)

t_cuts = {}
t_cuts["fp32"] = run("record")  # 기록 + fp32 컷
E_ = {k: torch.cat(rec[k]) for k in rec}
for v in variants: t_cuts[v] = run(v)
n = len(E_["fp32"])
def adj(E): return (E[:-1] * E[1:]).sum(1).numpy()
def match(a, b, tol=0.2):
    b = list(b); tp = 0
    for x in sorted(a):
        j = min(range(len(b)), key=lambda k: abs(b[k] - x), default=None)
        if j is not None and abs(b[j] - x) <= tol: tp += 1; b.pop(j)
    return tp
def f1(ref, hyp, tol=0.2):
    tp = match(ref, hyp, tol)
    if not ref and not hyp: return 1.0, 1.0, 1.0
    p = tp / len(hyp) if hyp else 0.0; r = tp / len(ref) if ref else 0.0
    return (2 * p * r / (p + r) if p + r else 0.0), p, r
rng = np.random.default_rng(42)
def boot(x, f=np.mean, B=1000):
    x = np.asarray(x); s = [f(x[rng.integers(0, len(x), len(x))]) for _ in range(B)]
    return float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))
fp_cuts = t_cuts["fp32"][0]
ref_cuts = None
if name == "fight-30s":
    r = json.load(open(f"{ROOT}/docs/reports/261118-04-experiment-fight/result.json"))
    ref_cuts = [s["start_ms"] / 1000 for s in r["shots"][1:]]
git = lambda *a: subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True).stdout.strip()
fp = {"git_head": git("rev-parse", "--short", "HEAD"), "branch": git("branch", "--show-current"),
      "lib_versions": {"torch": torch.__version__, "onnxruntime": ort.__version__, "onnx": onnx.__version__, "cv2": cv2.__version__},
      "thread_env": {"OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS"), "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS")},
      "host_load_1m": os.getloadavg()[0], "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "measure_lock_held": False}
OUTD = f"{ROOT}/docs/reports/261124-11-quantization-experiments/accuracy/clip"
os.makedirs(OUTD, exist_ok=True)
os.makedirs(f"{ROOT}/runs/quantization/clip", exist_ok=True)
torch.save({"frames": n, **{k: v for k, v in E_.items()}}, f"{ROOT}/runs/quantization/clip/emb_{name}.pt")
def fresh_run(var):
    k = 1
    while os.path.exists(f"{OUTD}/B2.1-{var}-{name}-run{k}.json"): k += 1
    return k
for v in ["fp32"] + variants:
    cos = (E_["fp32"] * E_[v]).sum(1).numpy()
    a0, a1 = adj(E_["fp32"]), adj(E_[v])
    cuts, dur, ncand = t_cuts[v]
    F, P, R = f1(fp_cuts, cuts)
    acc = {"frames": n, "cos_mean": float(cos.mean()), "cos_min": float(cos.min()), "cos_p5": float(np.percentile(cos, 5)),
           "cos_mean_boot95": boot(cos), "adj_sim_pearson": float(np.corrcoef(a0, a1)[0, 1]) if a0.std() > 0 and a1.std() > 0 else None,
           "adj_sim_mae": float(np.abs(a0 - a1).mean()), "adj_sim_mae_boot95": boot(np.abs(a0 - a1)),
           "adj_sim_min_fp32": float(a0.min()), "adj_sim_min_variant": float(a1.min()),
           "cuts_fp32": len(fp_cuts), "cuts_variant": len(cuts), "cut_count_diff": len(cuts) - len(fp_cuts),
           "cut_count_diff_pct": (len(cuts) - len(fp_cuts)) / max(len(fp_cuts), 1) * 100,
           "cut_f1_tol0.2": F, "cut_precision": P, "cut_recall": R, "candidates_pre_merge": ncand,
           "shots_fp32": len(fp_cuts) + 1, "shots_variant": len(cuts) + 1,
           "spurious_cut_vs_fp32": len(cuts) > len(fp_cuts)}
    if ref_cuts is not None:
        acc["cut_f1_vs_report_13shots"] = f1(ref_cuts, cuts)[0]; acc["cuts_report"] = len(ref_cuts)
    out = {"exp_id": "B2.1", "module": "scene_split", "variant": v if v != "fp32" else "fp32", "run": fresh_run(v),
           "input": name, "cpu_limit": 2, "env": "local-arm64", "env_fingerprint": fp,
           "metrics": {"model_file_mib": MD[v if v != "fp32" else "fp32"]["mib"], "model_sha256": MD[v if v != "fp32" else "fp32"]["sha256"]},
           "accuracy": acc, "cut_times_s": {"fp32": fp_cuts, "variant": cuts},
           "notes": "시간 지표 없음. 비교는 같은 arm64 환경 torch FP32 대 ORT 동적 int8. fp32 행은 자기 대조(항등). 부트스트랩은 프레임 단위 seed 42, B=1000."}
    json.dump(out, open(f"{OUTD}/B2.1-{v}-{name}-run{out['run']}.json", "w"), indent=1, ensure_ascii=False)
    print(v, json.dumps(acc, ensure_ascii=False))
