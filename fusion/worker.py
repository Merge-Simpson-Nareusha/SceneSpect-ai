"""Single-consumer process for queued Fusion analyses."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from . import jobs


VIDEO_ONNX = Path(os.environ.get("FUSION_VIDEO_ONNX", "/models/r2plus1d18-static-pc.onnx"))
VIDEO_ONNX_SHA256 = os.environ.get("FUSION_VIDEO_ONNX_SHA256", "").lower()
TIMEOUT = int(os.environ.get("FUSION_JOB_TIMEOUT_SECONDS", "21600"))
IDLE_SECONDS = float(os.environ.get("FUSION_WORKER_IDLE_SECONDS", "2"))
CLEANUP_INTERVAL_SECONDS = 3600


def run_subtitle_proofread(input_path: str, job_dir: Path, env: dict, timeout: float) -> dict:
    if timeout <= 0:
        return {"status": "failed", "error_code": "subtitle_timeout"}

    with tempfile.TemporaryDirectory(prefix="subtitles-", dir=job_dir) as directory:
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "subtitle_proofread", "--input", input_path,
                 "--output", directory, "--spellcheck-backend", "gemini"],
                cwd=Path(__file__).resolve().parents[1], env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            error_code = "subtitle_timeout"
        except OSError:
            error_code = "subtitle_process_failed"
        else:
            error_code = "subtitle_process_failed" if completed.returncode else None
        try:
            result = json.loads((Path(directory) / "subtitles.json").read_text(encoding="utf-8"))
            segments = result["segments"]
            rows = result["proofreading"]
            spellcheck = result["spellcheck"]
            if (not isinstance(segments, list) or not isinstance(rows, list)
                    or not all(isinstance(row, dict) for row in rows)):
                raise ValueError("Invalid subtitle output")
            review_status = spellcheck["status"]
        except (OSError, ValueError, TypeError, KeyError):
            return {"status": "failed", "error_code": error_code or "subtitle_output_invalid"}

    payload = {
        "ocr_backend": result.get("ocr_backend"),
        "segments": segments,
        "suggestions": [row for row in rows if row.get("status") == "suggestion"],
        "summary": spellcheck.get("summary", {}),
        "performance": result.get("performance", {}),
    }
    if error_code or review_status not in {"completed", "partial"}:
        return {"status": "failed", "error_code": error_code or "subtitle_proofreading_failed", **payload}
    if rows and all(row.get("status") == "not_checked" for row in rows):
        return {"status": "failed", "error_code": "subtitle_proofreading_failed", **payload}
    return {"status": "succeeded" if review_status == "completed" else "partial", **payload}


def run_job(job: dict) -> None:
    job_dir = jobs.JOBS_DIR / job["id"]
    output_path = Path(job["result_path"])
    work_dir = job_dir / "work"
    log_path = job_dir / "worker.log"
    env = os.environ.copy()
    env.setdefault("HF_HOME", "/cache/huggingface")
    env.setdefault("TFHUB_CACHE_DIR", "/cache/tfhub")
    subtitle_requested = job.get("subtitle_status") == "pending"
    failed_subtitle_status = "failed" if subtitle_requested else None

    try:
        worker_started = time.perf_counter()
        with log_path.open("a", encoding="utf-8") as log:
            subprocess.run(
                [sys.executable, "-m", "fusion.run", job["input_path"],
                 "--video-backend", "onnx-static-pc", "--video-onnx", str(VIDEO_ONNX),
                 "--out", str(output_path),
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
        subtitle_status = None
        if subtitle_requested:
            subtitle = run_subtitle_proofread(
                job["input_path"], job_dir, env, TIMEOUT - (time.perf_counter() - worker_started),
            )
            result["subtitle_proofread"] = subtitle
            subtitle_status = subtitle["status"]
        result["worker_timing"] = {
            "subprocess_ms": round((subprocess_finished - worker_started) * 1000),
            "result_validation_ms": round((validation_finished - validation_started) * 1000),
            "runtime_before_status_update_ms": round((time.perf_counter() - worker_started) * 1000),
        }
        temporary_path = output_path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary_path.replace(output_path)
    except subprocess.TimeoutExpired:
        jobs.finish(job["id"], "failed", "analysis_timeout", subtitle_status=failed_subtitle_status)
    except (subprocess.CalledProcessError, OSError, ValueError, json.JSONDecodeError):
        jobs.finish(job["id"], "failed", "analysis_failed", subtitle_status=failed_subtitle_status)
    else:
        jobs.finish(job["id"], "succeeded", subtitle_status=subtitle_status)


def main() -> None:
    if TIMEOUT <= 0 or IDLE_SECONDS <= 0:
        raise SystemExit("Fusion worker timeout and idle interval must be positive")
    if not VIDEO_ONNX.is_file():
        raise SystemExit(f"Fusion static QDQ ONNX model not found: {VIDEO_ONNX}")
    if len(VIDEO_ONNX_SHA256) != 64 or any(c not in "0123456789abcdef" for c in VIDEO_ONNX_SHA256):
        raise SystemExit("FUSION_VIDEO_ONNX_SHA256 must be a 64-character SHA-256 digest")
    checksum = hashlib.sha256()
    with VIDEO_ONNX.open("rb") as model_file:
        for chunk in iter(lambda: model_file.read(8 * 1024 * 1024), b""):
            checksum.update(chunk)
    digest = checksum.hexdigest()
    if digest != VIDEO_ONNX_SHA256:
        raise SystemExit(f"Fusion static QDQ model SHA-256 mismatch: {digest}")
    import onnxruntime as ort

    if "CPUExecutionProvider" not in ort.get_available_providers():
        raise SystemExit("ONNX Runtime CPUExecutionProvider is unavailable")
    try:
        ort.InferenceSession(str(VIDEO_ONNX), providers=["CPUExecutionProvider"])
    except Exception as exc:
        raise SystemExit(f"Fusion static QDQ model cannot be loaded: {exc}") from exc
    import torch

    if os.environ.get("FUSION_REQUIRE_CUDA", "1") == "1" and not torch.cuda.is_available():
        raise SystemExit("CUDA is required but unavailable in the worker container")
    from audio_events import yamnet

    if not yamnet.AVAILABLE:
        raise SystemExit("TensorFlow and TensorFlow Hub are required for Fusion audio analysis")
    print(f"Fusion worker ready: CUDA={torch.cuda.is_available()}, video_backend=onnx-static-pc, model={digest}", flush=True)
    jobs.initialize()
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
        job = jobs.claim_next()
        if job is None:
            time.sleep(IDLE_SECONDS)
            continue
        run_job(job)


if __name__ == "__main__":
    main()
