#!/usr/bin/env python3
"""Run paired Fusion CLI measurements for deploy FP32 and static QDQ snapshots."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

import numpy as np
import psutil
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, f1_score,
                             precision_score, recall_score, roc_auc_score)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def schedule(sample_ids):
    rows = []
    for rep in range(1, 4):
        for i, sample_id in enumerate(sample_ids):
            models = ("fp32", "static_qdq") if (rep + i) % 2 else ("static_qdq", "fp32")
            rows.extend({"repeat": rep, "sample_id": sample_id, "model": model}
                        for model in models)
    return rows


def metric_row(labels, scores):
    pred = [int(x >= 0.5) for x in scores]
    return {
        "n_windows": len(labels),
        "accuracy": float(accuracy_score(labels, pred)),
        "balanced_accuracy": float(balanced_accuracy_score(labels, pred)),
        "violence_precision": float(precision_score(labels, pred, zero_division=0)),
        "violence_recall": float(recall_score(labels, pred, zero_division=0)),
        "violence_f1": float(f1_score(labels, pred, zero_division=0)),
        "auroc": float(roc_auc_score(labels, scores)),
    }


def self_check():
    rows = schedule(["v", "n"])
    assert len(rows) == 12
    for sample_id in ("v", "n"):
        for rep in (1, 2, 3):
            pair = [r["model"] for r in rows if r["sample_id"] == sample_id and r["repeat"] == rep]
            assert pair in (["fp32", "static_qdq"], ["static_qdq", "fp32"])
    assert metric_row([1, 1, 0, 0], [.9, .7, .2, .1])["accuracy"] == 1.0
    class FakeProc:
        def children(self, recursive=True):
            raise PermissionError
        def memory_info(self):
            return type("Memory", (), {"rss": 1024})()
        def cpu_times(self):
            return type("Times", (), {"user": 1.0, "system": 0.5})()
    assert sample_tree(FakeProc()) == (1024, 1.5, "process_only_permission_denied")
    print("self-check: balanced paired order and binary metrics OK")


def sample_tree(proc):
    peak_rss = cpu_seconds = 0.0
    scope = "process_tree"
    try:
        processes = [proc] + proc.children(recursive=True)
    except (psutil.NoSuchProcess, psutil.AccessDenied, PermissionError):
        processes = [proc]
        scope = "process_only_permission_denied"
    for item in processes:
        try:
            peak_rss += item.memory_info().rss
            times = item.cpu_times()
            cpu_seconds += times.user + times.system
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return peak_rss, cpu_seconds, scope


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--self-check", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--repo", type=Path)
    p.add_argument("--deploy-root", type=Path)
    p.add_argument("--quantized-root", type=Path)
    p.add_argument("--manifest", type=Path)
    p.add_argument("--warmup", type=Path)
    p.add_argument("--checkpoint", type=Path)
    p.add_argument("--onnx", type=Path)
    p.add_argument("--python", type=Path)
    p.add_argument("--sites", nargs="+", type=Path)
    p.add_argument("--cache", type=Path)
    p.add_argument("--outdir", type=Path)
    p.add_argument("--deploy-commit")
    p.add_argument("--quantized-commit")
    a = p.parse_args()
    if a.self_check:
        self_check()
        return
    assert all((a.repo, a.deploy_root, a.quantized_root, a.manifest, a.warmup,
                a.checkpoint, a.onnx, a.python, a.sites, a.cache, a.outdir,
                a.deploy_commit, a.quantized_commit))

    a.repo = a.repo.resolve()
    a.manifest = a.manifest.resolve()
    a.warmup = a.warmup.resolve()
    a.checkpoint = a.checkpoint.resolve()
    a.onnx = a.onnx.resolve()
    a.python = a.python.resolve()
    a.cache = a.cache.resolve()
    a.outdir = a.outdir.resolve()
    a.outdir.mkdir(parents=True, exist_ok=True)
    (a.outdir / "raw").mkdir(exist_ok=True)
    (a.outdir / "logs").mkdir(exist_ok=True)
    a.cache.mkdir(parents=True, exist_ok=True)
    manifest_bytes = a.manifest.read_bytes()
    with a.manifest.open(newline="", encoding="utf-8-sig") as f:
        samples = list(csv.DictReader(f))
    assert samples and {int(row["label"]) for row in samples} == {0, 1}
    assert len({row["sample_id"] for row in samples}) == len(samples)
    assert all((a.repo / row["file"]).is_file() for row in samples)

    roots = {"fp32": a.deploy_root.resolve(), "static_qdq": a.quantized_root.resolve()}
    model_files = {"fp32": a.checkpoint.resolve(), "static_qdq": a.onnx.resolve()}
    env_base = os.environ.copy()
    env_base.update({
        "OMP_NUM_THREADS": "10", "OMP_THREAD_LIMIT": "10", "MKL_NUM_THREADS": "10",
        "OPENBLAS_NUM_THREADS": "10", "TF_NUM_INTRAOP_THREADS": "10",
        "TF_NUM_INTEROP_THREADS": "1", "WHISPER_DEVICE": "cpu",
        "WHISPER_COMPUTE_TYPE": "int8", "HF_HOME": str(a.cache / "hf"),
        "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        "TFHUB_CACHE_DIR": str(a.cache / "tfhub"), "TORCH_HOME": str(a.cache / "torch"),
        "MPLCONFIGDIR": str(a.cache / "mpl"),
    })
    env_base["PYTHONPATH"] = os.pathsep.join(str(x.resolve()) for x in a.sites)
    probe = """import importlib.metadata as m, json
names = ('torch','onnxruntime','opencv-python-headless','transformers','faster-whisper','ctranslate2','tensorflow','tensorflow-hub')
versions = {}
for name in names:
    try: versions[name] = m.version(name)
    except m.PackageNotFoundError: versions[name] = None
print(json.dumps(versions))"""
    versions = json.loads(subprocess.run([str(a.python), "-c", probe], env=env_base,
                                         capture_output=True, text=True, check=True).stdout)

    records = []
    ledger = a.outdir / "raw-runs.jsonl"
    if a.resume and ledger.is_file():
        prior_records = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line]
        for r in prior_records:
            if r["return_code"] != 0:
                continue
            output = Path(r["output_json"])
            source = output if output.is_absolute() else roots[r["model"]] / output
            target = a.outdir / "raw" / output.name
            if source.is_file() and not target.is_file():
                shutil.copy2(source, target)
            if not target.is_file():
                continue
            r["output_json"] = str(target)
            r["fusion_performance"] = json.loads(target.read_text(encoding="utf-8")).get("performance", {})
            records.append(r)
        ledger.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    samples_by_id = {row["sample_id"]: row for row in samples}
    ids = list(samples_by_id)

    def run(model, video, run_id, repeat=None, warmup=False):
        prior = next((r for r in records if r["run_id"] == run_id and r["return_code"] == 0), None)
        if prior and Path(prior["output_json"]).is_file():
            return
        root = roots[model]
        env = env_base.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            [str(root), *(str(x.resolve()) for x in a.sites)]
        )
        # Speech model artifacts and VAD caches are shared to avoid duplicate downloads.
        speech_work = root / "speech" / "work"
        shared = a.cache / "speech-work"
        shared.mkdir(parents=True, exist_ok=True)
        if not speech_work.exists():
            speech_work.symlink_to(shared, target_is_directory=True)
        output = a.outdir / "raw" / f"{run_id}.json"
        work = a.outdir / "work" / run_id
        cmd = [str(a.python.resolve()), "-m", "fusion.run", str(video), "--threshold", "0.5",
               "--out", str(output), "--work", str(work)]
        if model == "fp32":
            cmd += ["--ckpt", str(model_files[model])]
        else:
            cmd += ["--video-backend", "onnx-static-pc", "--video-onnx", str(model_files[model])]
        log_path = a.outdir / "logs" / f"{run_id}.log"
        start = time.perf_counter()
        peak_rss = max_cpu = 0.0
        resource_scopes = set()
        with log_path.open("w", encoding="utf-8") as log:
            proc = psutil.Popen(cmd, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
            while proc.poll() is None:
                rss, cpu, scope = sample_tree(proc)
                resource_scopes.add(scope)
                peak_rss = max(peak_rss, rss)
                max_cpu = max(max_cpu, cpu)
                time.sleep(0.5)
            rss, cpu, scope = sample_tree(proc)
            resource_scopes.add(scope)
            peak_rss = max(peak_rss, rss)
            max_cpu = max(max_cpu, cpu)
        wall = time.perf_counter() - start
        rec = {"run_id": run_id, "model": model, "repeat": repeat, "warmup": warmup,
               "input": str(video), "return_code": proc.returncode, "wall_seconds": wall,
               "cpu_seconds": max_cpu, "cpu_cores_average": max_cpu / wall,
               "cpu_utilization_pct_total_cores": max_cpu / (wall * (psutil.cpu_count(logical=False) or 1)) * 100,
               "peak_process_tree_rss_mib": peak_rss / (1024 * 1024),
               "resource_scope": "+".join(sorted(resource_scopes)),
               "output_json": str(output), "log": str(log_path)}
        if proc.returncode == 0 and output.is_file():
            rec["fusion_performance"] = json.loads(output.read_text(encoding="utf-8")).get("performance", {})
        records.append(rec)
        with ledger.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if proc.returncode:
            raise RuntimeError(f"{run_id} exited {proc.returncode}; see {log_path}")

    for model in ("fp32", "static_qdq"):
        run(model, a.warmup.resolve(), f"warmup-{model}", warmup=True)
    order = schedule(ids)
    for trial in order:
        sample = samples_by_id[trial["sample_id"]]
        run(trial["model"], a.repo / sample["file"],
            f"{trial['model']}-{trial['sample_id']}-r{trial['repeat']:02d}", repeat=trial["repeat"])

    measured = [r for r in records if not r["warmup"]]
    assert len(measured) == len(order)
    by_model = {}
    for model in roots:
        runs = [r for r in measured if r["model"] == model]
        outfiles = {r["run_id"]: json.loads(Path(r["output_json"]).read_text()) for r in runs}
        first_scores, first_labels = [], []
        for row in samples:
            run_id = f"{model}-{row['sample_id']}-r01"
            scored = outfiles[run_id].get("windows", [])
            for item in scored:
                if item.get("score") is not None:
                    first_scores.append(float(item["score"]))
                    first_labels.append(int(row["label"]))
        stage_samples = {}
        for r in runs:
            perf = r.get("fusion_performance", {}).get("stages", {})
            for stage, data in perf.items():
                duration = data.get("elapsed_ms") if isinstance(data, dict) else None
                if duration is not None:
                    stage_samples.setdefault(stage, []).append(float(duration) / 1000)
        by_model[model] = {
            "label_metrics_first_measured_repeat": metric_row(first_labels, first_scores),
            "e2e_wall_seconds": {"p50": float(np.percentile([r["wall_seconds"] for r in runs], 50)),
                                 "p95": float(np.percentile([r["wall_seconds"] for r in runs], 95))},
            "peak_rss_mib": {"max": max(r["peak_process_tree_rss_mib"] for r in runs),
                             "p50": float(np.percentile([r["peak_process_tree_rss_mib"] for r in runs], 50))},
            "cpu_seconds_p50": float(np.percentile([r["cpu_seconds"] for r in runs], 50)),
            "cpu_cores_average_p50": float(np.percentile([r["cpu_cores_average"] for r in runs], 50)),
            "cpu_utilization_pct_total_cores_p50": float(np.percentile([r["cpu_utilization_pct_total_cores"] for r in runs], 50)),
            "stage_seconds_p50_p95": {k: {"p50": float(np.percentile(v, 50)), "p95": float(np.percentile(v, 95))}
                                       for k, v in stage_samples.items()},
        }

    ref_id = ids[0]
    fp = json.loads((a.outdir / "raw" / f"fp32-{ref_id}-r01.json").read_text())
    qd = json.loads((a.outdir / "raw" / f"static_qdq-{ref_id}-r01.json").read_text())
    compare_rows = []
    for sample_id in ids:
        fpw = json.loads((a.outdir / "raw" / f"fp32-{sample_id}-r01.json").read_text()).get("windows", [])
        qdw = json.loads((a.outdir / "raw" / f"static_qdq-{sample_id}-r01.json").read_text()).get("windows", [])
        keyed = lambda xs: {(x["start_ms"], x["end_ms"]): float(x["score"]) for x in xs if x.get("score") is not None}
        fpm, qdm = keyed(fpw), keyed(qdw)
        for key in sorted(fpm.keys() & qdm.keys()):
            compare_rows.append((fpm[key], qdm[key]))
    a_score = np.array([x for x, _ in compare_rows], dtype=float)
    b_score = np.array([y for _, y in compare_rows], dtype=float)
    corr = float(np.corrcoef(a_score, b_score)[0, 1]) if len(a_score) > 1 and np.std(a_score) and np.std(b_score) else None
    result = {
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "protocol": {"threshold": 0.5, "warmups_per_model": 1, "measured_repetitions": 3,
                     "concurrent_requests": 1, "serial_counterbalanced_order": order,
                     "thread_environment": {k: env_base[k] for k in ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT", "TF_NUM_INTRAOP_THREADS", "TF_NUM_INTEROP_THREADS", "WHISPER_DEVICE", "WHISPER_COMPUTE_TYPE")},
                     "torch_threads": "10 via OMP_NUM_THREADS; verify runtime",
                     "onnxruntime_threads": "runtime default: physical-core count (10); no session override in candidate code",
                     "whisper_threads": "6 from speech.config.CPU_THREADS",
                     "gpu": "not used; local Fusion path selects CPU (CUDA unavailable)",
                     "score_metrics_use": "source-level labels applied to first-repetition Fusion window scores; descriptive only"},
        "data": {"manifest": str(a.manifest), "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                 "total_bytes": sum(int(x["bytes"]) for x in samples),
                 "sample_count": len(samples), "source_groups": len({x["source_youtube_id"] for x in samples}),
                 "samples": [{k: x[k] for k in ("sample_id", "label", "source_youtube_id", "bytes", "sha256", "duration_seconds")} for x in samples]},
        "environment": {"os": platform.platform(), "architecture": platform.machine(), "cpu_model": subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip(),
                        "cpu_physical_cores": psutil.cpu_count(logical=False), "cpu_logical_cores": psutil.cpu_count(),
                        "ram_bytes": psutil.virtual_memory().total, "runtime_versions": versions,
                        "python": platform.python_version(),
                        "gpu_utilization_pct": None, "gpu_vram_mib": None},
        "code_commits": {"fp32_deploy": a.deploy_commit, "static_qdq": a.quantized_commit},
        "models": {k: {"path": str(v), "bytes": v.stat().st_size, "sha256": digest(v)} for k, v in model_files.items()},
        "results": by_model,
        "score_preservation": {"paired_windows": len(compare_rows), "score_mae": float(np.mean(np.abs(a_score-b_score))) if len(a_score) else None,
                               "pearson": corr, "threshold_0_5_flips": int(np.count_nonzero((a_score >= .5) != (b_score >= .5))) if len(a_score) else None},
        "run_records": records,
    }
    (a.outdir / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"summary": str(a.outdir / "summary.json"), "records": len(records), "models": list(roots)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
