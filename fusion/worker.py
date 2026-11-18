"""Single-consumer process for queued Fusion analyses."""

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import be_client, jobs
from .contract import to_service_contract


CHECKPOINT = Path(os.environ.get("FUSION_CHECKPOINT", "/models/r2plus1d18/best_randomsplit.pt"))
CHECKPOINT_SHA256 = os.environ.get(
    "FUSION_CHECKPOINT_SHA256",
    "6893832eb570a4cfd8fe1fdcc75fbe5f225baaeb9ee64d5bb1822f31a514fcdf",
)
TIMEOUT = int(os.environ.get("FUSION_JOB_TIMEOUT_SECONDS", "21600"))
IDLE_SECONDS = float(os.environ.get("FUSION_WORKER_IDLE_SECONDS", "2"))
CLEANUP_INTERVAL_SECONDS = 3600
# ASSUMPTION: 5초 간격은 BE 요청 제한 미확정 상태의 기본값. 단계가 바뀔 때만 전송한다.
PROGRESS_INTERVAL_SECONDS = float(os.environ.get("FUSION_PROGRESS_INTERVAL_SECONDS", "5"))


def watch_progress(be_id: str, path: Path, stop: threading.Event) -> None:
    """subprocess가 갱신하는 단계 파일을 읽어 바뀔 때만 BE에 보고한다."""
    last = None
    while not stop.wait(PROGRESS_INTERVAL_SECONDS):
        try:
            stages = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if stages != last:
            be_client.report_progress(be_id, "running", stages)
            last = stages


def deliver(job: dict, result: dict) -> str | None:
    """결과를 BE로 전송하고 실패 코드를 반환한다(성공·미사용은 None)."""
    if not job["be_analysis_id"]:
        return None
    if not be_client.enabled():
        jobs.set_delivery(job["id"], "skipped", "be_base_url_not_configured")
        return None
    # CONTRACT: BE에는 원시 결과가 아닌 서비스 payload v1.0만 보낸다(영상 경로 제외).
    try:
        be_client.send_result(job["be_analysis_id"], to_service_contract(result))
    except be_client.DeliveryError as exc:
        jobs.set_delivery(job["id"], "failed", exc.code)
        return "result_delivery_failed"
    jobs.set_delivery(job["id"], "delivered")
    return None


def run_job(job: dict) -> None:
    job_dir = jobs.JOBS_DIR / job["id"]
    output_path = Path(job["result_path"])
    work_dir = job_dir / "work"
    log_path = job_dir / "worker.log"
    progress_path = job_dir / "progress.json"
    env = os.environ.copy()
    env.setdefault("HF_HOME", "/cache/huggingface")
    env.setdefault("TFHUB_CACHE_DIR", "/cache/tfhub")
    be_id = job["be_analysis_id"] if be_client.enabled() else None
    stop = threading.Event()
    if be_id:
        be_client.report_progress(be_id, "running")
        threading.Thread(target=watch_progress, args=(be_id, progress_path, stop),
                         daemon=True).start()

    error_code = None
    try:
        worker_started = time.perf_counter()
        with log_path.open("a", encoding="utf-8") as log:
            subprocess.run(
                [sys.executable, "-m", "fusion.run", job["input_path"],
                 "--ckpt", str(CHECKPOINT), "--out", str(output_path),
                 "--work", str(work_dir), "--progress-file", str(progress_path)],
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
        error_code = "analysis_timeout"
    except (subprocess.CalledProcessError, OSError, ValueError, json.JSONDecodeError):
        error_code = "analysis_failed"
    # CONSTRAINT: 감시 스레드는 최종 보고와 겹치지 않도록 전송 전에 멈춘다.
    stop.set()

    # WHY: 전송을 끝낸 뒤 완료 처리해야 전송 중 중단돼도 재큐잉 후 같은 ID로 교체 저장된다.
    delivery_error = deliver(job, result) if error_code is None else None
    if error_code:
        jobs.finish(job["id"], "failed", error_code)
    else:
        # WHY: 전송이 실패해도 분석은 성공이라 GET /result로 결과를 받을 수 있어야 한다.
        jobs.finish(job["id"], "succeeded")
    if be_id:
        stages = _read_stages(progress_path)
        failure = error_code or delivery_error
        be_client.report_progress(be_id, "failed" if failure else "completed", stages, failure)


def _read_stages(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def main() -> None:
    if TIMEOUT <= 0 or IDLE_SECONDS <= 0:
        raise SystemExit("Fusion worker timeout and idle interval must be positive")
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
