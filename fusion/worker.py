"""Single-consumer process for queued Fusion analyses."""

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import callback, jobs


CHECKPOINT = Path(os.environ.get("FUSION_CHECKPOINT", "/models/r2plus1d18/best_randomsplit.pt"))
CHECKPOINT_SHA256 = os.environ.get(
    "FUSION_CHECKPOINT_SHA256",
    "6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf",
)
TIMEOUT = int(os.environ.get("FUSION_JOB_TIMEOUT_SECONDS", "21600"))
IDLE_SECONDS = float(os.environ.get("FUSION_WORKER_IDLE_SECONDS", "2"))
CLEANUP_INTERVAL_SECONDS = 3600


def run_job(job: dict) -> None:
    job_dir = jobs.JOBS_DIR / job["id"]
    output_path = Path(job["result_path"])
    work_dir = job_dir / "work"
    log_path = job_dir / "worker.log"
    env = os.environ.copy()
    env.setdefault("HF_HOME", "/cache/huggingface")
    env.setdefault("TFHUB_CACHE_DIR", "/cache/tfhub")

    try:
        worker_started = time.perf_counter()
        with log_path.open("a", encoding="utf-8") as log:
            subprocess.run(
                [sys.executable, "-m", "fusion.run", job["input_path"],
                 "--ckpt", str(CHECKPOINT), "--out", str(output_path),
                 "--work", str(work_dir)],
                cwd=Path(__file__).resolve().parents[1],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=TIMEOUT,
            )
        subprocess_finished = time.perf_counter()
        validation_started = time.perf_counter()
        result = json.loads(output_path.read_text(encoding="utf-8"))
        if not isinstance(result, dict) or not {"shots", "events", "settings"}.issubset(result):
            raise ValueError("Fusion output is missing required keys")
        validation_finished = time.perf_counter()
        result["worker_timing"] = {
            "subprocess_ms": round((subprocess_finished - worker_started) * 1000),
            "result_validation_ms": round((validation_finished - validation_started) * 1000),
            "runtime_before_status_update_ms": round((validation_finished - worker_started) * 1000),
        }
        output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    except subprocess.TimeoutExpired:
        jobs.finish(job["id"], "failed", "analysis_timeout")
    except (subprocess.CalledProcessError, OSError, ValueError, json.JSONDecodeError):
        jobs.finish(job["id"], "failed", "analysis_failed")
    else:
        jobs.finish(job["id"], "succeeded")


def main() -> None:
    if TIMEOUT <= 0 or IDLE_SECONDS <= 0:
        raise SystemExit("Fusion worker timeout and idle interval must be positive")
    callback.validate_config()
    if not CHECKPOINT.is_file():
        raise SystemExit(f"Fusion checkpoint not found: {CHECKPOINT}")
    checksum = hashlib.sha256()
    with CHECKPOINT.open("rb") as checkpoint:
        for chunk in iter(lambda: checkpoint.read(8 * 1024 * 1024), b""):
            checksum.update(chunk)
    digest = checksum.hexdigest()
    if digest != CHECKPOINT_SHA256:
        raise SystemExit(f"Fusion checkpoint SHA-256 mismatch: {digest}")
    import torch

    if os.environ.get("FUSION_REQUIRE_CUDA", "1") == "1" and not torch.cuda.is_available():
        raise SystemExit("CUDA is required but unavailable in the worker container")
    from audio_events import yamnet

    if not yamnet.AVAILABLE:
        raise SystemExit("TensorFlow and TensorFlow Hub are required for Fusion audio analysis")
    print(f"Fusion worker ready: CUDA={torch.cuda.is_available()}, checkpoint={digest}", flush=True)
    jobs.initialize()
    jobs.set_state("video_backend", "torch")
    jobs.set_state("video_model_sha256", digest)
    jobs.requeue_interrupted()
    jobs.mark_worker_heartbeat()

    def heartbeat() -> None:
        while True:
            time.sleep(10)
            jobs.mark_worker_heartbeat()

    threading.Thread(target=heartbeat, daemon=True).start()
    last_cleanup = 0.0
    while True:
        current = time.monotonic()
        if current - last_cleanup >= CLEANUP_INTERVAL_SECONDS:
            removed = jobs.cleanup_expired()
            if removed:
                print(f"Removed {removed} expired analyses", flush=True)
            last_cleanup = current
        if callback.URL:
            callback.deliver_due()
        job = jobs.claim_next()
        if job is None:
            time.sleep(IDLE_SECONDS)
            continue
        run_job(job)


if __name__ == "__main__":
    main()
