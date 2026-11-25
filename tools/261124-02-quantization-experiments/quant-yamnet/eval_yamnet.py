"""W5 YAMNet 정확도: TF FP32 vs ONNX FP32/동적 int8 (같은 환경). 시간 지표 없음.
사용: python eval_yamnet.py <variant: onnx-fp32|onnx-int8-dynamic> <onnx경로> <run>
"""
import csv, json, subprocess, sys, time, os, hashlib
import numpy as np

ROOT = "/Users/dgsw19/Documents/USER-Charlotte-Code/Merge-simpson"
Y = f"{ROOT}/runs/quantization/yamnet"
OUT = f"{ROOT}/docs/reports/261124-11-quantization-experiments/accuracy/yamnet"
TARGETS = ("Shout", "Yell", "Screaming", "Slap, smack", "Slam")
THR = 0.3


def names():
    return [r[2] for r in list(csv.reader(open(f"{Y}/yamnet-1/assets/yamnet_class_map.csv")))[1:]]


def wav():
    import soundfile as sf
    a, r = sf.read(f"{Y}/pilot-5min.wav", dtype="float32")
    assert r == 16000 and a.ndim == 1
    return a


def tf_scores(a):
    cache = f"{Y}/tf-fp32-scores.npy"
    if os.path.exists(cache):
        return np.load(cache)
    import tensorflow as tf
    tf.config.set_visible_devices([], "GPU")
    m = tf.saved_model.load(f"{Y}/yamnet-1")
    s = m(a)[0].numpy()
    np.save(cache, s)
    return s


def ort_scores(path, a):
    import onnxruntime as ort
    so = ort.SessionOptions(); so.intra_op_num_threads = 1; so.inter_op_num_threads = 1
    s = ort.InferenceSession(path, so, providers=["CPUExecutionProvider"])
    inp = s.get_inputs()[0]
    outs = s.run(None, {inp.name: a})
    # scores = (N,521) 출력 선택
    return next(o for o in outs if o.ndim == 2 and o.shape[1] == 521)


def boot(x, f, n=1000, seed=42):
    rng = np.random.default_rng(seed)
    v = [f(x[rng.integers(0, len(x), len(x))]) for _ in range(n)]
    return float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))


def main(variant, onnx, run):
    a = wav(); nm = names(); ti = [i for i, n in enumerate(nm) if n in TARGETS]
    ref = tf_scores(a); cand = ort_scores(onnx, a)
    n = min(len(ref), len(cand))
    assert abs(len(ref) - len(cand)) <= 1, (len(ref), len(cand))
    ref, cand = ref[:n], cand[:n]
    base = json.load(open(f"{ROOT}/docs/reports/261124-02-pilot-5min/result.json"))["audio_patches"]
    # 기준선 재현: TF(arm64) 최고 타깃 점수 vs 기준선(amd64 Docker)
    top = ref[:, ti].max(1); bs = np.array([p["score"] for p in base])
    m = min(len(bs), n)
    d_base = np.abs(top[:m] - bs[:m])
    labels_ok = np.mean([nm[ti[int(np.argmax(ref[i, ti]))]] == base[i]["label"] for i in range(m)])
    d = np.abs(cand[:, ti] - ref[:, ti])  # (N,5)
    d_cls = d.mean(0)
    dmax = np.abs(cand[:, ti].max(1) - top)
    k5 = np.array([set(np.argsort(-ref[i])[:5]) == set(np.argsort(-cand[i])[:5]) for i in range(n)])
    k5_any = np.array([len(set(np.argsort(-ref[i])[:5]) & set(np.argsort(-cand[i])[:5])) / 5 for i in range(n)])
    top1 = np.array([np.argmax(ref[i]) == np.argmax(cand[i]) for i in range(n)])
    ct = cand[:, ti].max(1)
    flips = int(((top >= THR) != (ct >= THR)).sum())
    pm = d.mean(1)
    acc = {
        "n_patches": n, "baseline_n_patches": len(base),
        "tf_vs_baseline_score_abs_mean": float(d_base.mean()), "tf_vs_baseline_score_abs_max": float(d_base.max()),
        "tf_vs_baseline_label_match": float(labels_ok),
        "top5_set_match": float(k5.mean()), "top5_overlap_mean": float(k5_any.mean()), "top1_match": float(top1.mean()),
        "e4_score_abs_mean": float(d.mean()), "e4_score_abs_max": float(d.max()),
        "e4_score_abs_mean_by_class": {nm[i]: float(v) for i, v in zip(ti, d_cls)},
        "patch_top_target_abs_max": float(dmax.max()),
        "gate_flips_at_0.3": flips, "gate_flip_rate": flips / n,
        "gate_positive_ref": int((top >= THR).sum()), "gate_positive_cand": int((ct >= THR).sum()),
        "e4_score_abs_mean_boot95_lo": boot(pm, np.mean)[0], "e4_score_abs_mean_boot95_hi": boot(pm, np.mean)[1],
        "top5_set_match_boot95_lo": boot(k5.astype(float), np.mean)[0], "top5_set_match_boot95_hi": boot(k5.astype(float), np.mean)[1],
        "proposed_pass_mean_le_0.02": bool(d.mean() <= 0.02), "proposed_pass_flip_le_1pct": bool(flips / n <= 0.01),
    }
    git = lambda *x: subprocess.run(["git", "-C", ROOT, *x], capture_output=True, text=True).stdout.strip()
    import onnxruntime, tensorflow
    res = {
        "exp_id": "B3.1", "module": "audio_events", "variant": variant, "run": int(run), "input": "pilot-5min",
        "cpu_limit": 1, "env": "local-arm64",
        "env_fingerprint": {"git_head": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
                            "lib_versions": {"onnxruntime": onnxruntime.__version__, "tensorflow": tensorflow.__version__, "numpy": np.__version__},
                            "thread_env": {"OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS")},
                            "host_load_1m": os.getloadavg()[0], "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                            "measure_lock_held": False},
        "metrics": {"model_file_mib": os.path.getsize(onnx) / 2**20, "model_sha256": hashlib.sha256(open(onnx, "rb").read()).hexdigest()},
        "accuracy": acc,
        "notes": "정확도 전용(시간 지표 없음). 기준 = 같은 환경 TF SavedModel FP32. 임계 0.3 뒤집힘은 패치 단위(타깃 5클래스 최대점수). 합격 기준은 제안값(미확정).",
    }
    p = f"{OUT}/B3.1-{variant}-run{run}.json"
    assert not os.path.exists(p), p
    json.dump(res, open(p, "w"), indent=2, ensure_ascii=False)
    print(json.dumps(acc, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:4])
