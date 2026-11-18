#!/usr/bin/env python3
"""Submit one local video to the running Fusion API and save result/timing JSON."""

import argparse
import json
import mimetypes
import os
from pathlib import Path
import subprocess
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid


ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "data/261118-01-spoken-words/Spoken_Words.webm"
OUTPUT = ROOT / "docs/reports/261118-03-fusion-spoken-words"
API = os.environ.get("FUSION_API_URL", "http://127.0.0.1:8080").rstrip("/")


def api_key():
    if os.environ.get("FUSION_API_KEY"):
        return os.environ["FUSION_API_KEY"]
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == "FUSION_API_KEY":
            return value.strip().strip('"\'')
    raise SystemExit("FUSION_API_KEY not found in environment or .env")


def request_json(url: str, token: str, data: bytes | None = None, content_type: str | None = None):
    headers = {"Authorization": f"Bearer {token}"}
    if content_type:
        headers["Content-Type"] = content_type
    try:
        with urlopen(Request(url, data=data, headers=headers), timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        raise SystemExit(f"Fusion API returned HTTP {exc.code}: {exc.read().decode(errors='replace')}") from exc


def sample_cpu(container, started, samples, stop):
    """docker stats를 반복 호출해 컨테이너 CPU%·메모리를 (제출 기준 경과초)로 기록한다."""
    while not stop.is_set():
        out = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}|{{.MemUsage}}", container],
            capture_output=True, text=True,
        ).stdout.strip()
        if "|" in out:
            cpu, mem = out.split("|", 1)
            samples.append({"t": round(time.monotonic() - started, 2), "cpu_percent": float(cpu.rstrip("%")),
                            "mem": mem.split("/")[0].strip()})


def main() -> None:
    global VIDEO, OUTPUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=VIDEO)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--container", default="merge-simpson-worker-1")
    parser.add_argument("--cpu-limit", type=int, default=4)
    args = parser.parse_args()
    VIDEO, OUTPUT = (ROOT / args.video).resolve(), (ROOT / args.output_dir).resolve()
    if not VIDEO.is_file():
        raise SystemExit(f"Video not found: {VIDEO}")
    token = api_key()
    boundary = f"----fusion-{uuid.uuid4().hex}"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"{VIDEO.name}\"\r\n"
        f"Content-Type: {mimetypes.guess_type(VIDEO.name)[0] or 'video/mp4'}\r\n\r\n"
    ).encode() + VIDEO.read_bytes() + f"\r\n--{boundary}--\r\n".encode()

    submit_started = time.monotonic()
    samples, stop = [], threading.Event()
    sampler = threading.Thread(target=sample_cpu, args=(args.container, submit_started, samples, stop), daemon=True)
    sampler.start()
    accepted = request_json(f"{API}/v1/analyses", token, body, f"multipart/form-data; boundary={boundary}")
    accepted_at = time.monotonic()
    job_id = accepted["analysis_id"]
    status_url = f"{API}{accepted['status_url']}"
    result_url = f"{API}{accepted['result_url']}"
    running_at = None
    print(f"Submitted analysis {job_id}; polling worker status.", flush=True)

    while True:
        status = request_json(status_url, token)
        observed_at = time.monotonic()
        if status["status"] == "running" and running_at is None:
            running_at = observed_at
        if status["status"] in ("succeeded", "failed"):
            break
        time.sleep(0.75)

    finished_at = time.monotonic()
    stop.set()
    sampler.join()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    summary = {
        "video": str(VIDEO.relative_to(ROOT)),
        "video_bytes": VIDEO.stat().st_size,
        "analysis_id": job_id,
        "status": status["status"],
        "error_code": status.get("error_code"),
        "poll_interval_seconds": 0.75,
        "upload_and_queue_accept_seconds": round(accepted_at - submit_started, 3),
        "queue_wait_observed_seconds": round((running_at or accepted_at) - accepted_at, 3),
        "worker_duration_observed_seconds": round(finished_at - (running_at or accepted_at), 3),
        "end_to_end_observed_seconds": round(finished_at - submit_started, 3),
        "cpu_limit": args.cpu_limit,
        "host_cpu_cores": os.cpu_count(),
        "queue_started_at_seconds": round(accepted_at - submit_started, 3),
        "running_observed_at_seconds": round((running_at or accepted_at) - submit_started, 3),
        "cpu_samples": samples,
        "timing_note": "Queue and worker boundaries are observed by 0.75-second status polling; stage timings are emitted by fusion.run.",
    }
    if status["status"] == "succeeded":
        result = request_json(result_url, token)
        (OUTPUT / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary["performance"] = result.get("performance")
        summary["worker_timing"] = result.get("worker_timing")
    (OUTPUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    if status["status"] != "succeeded":
        raise SystemExit("Fusion worker did not succeed; see summary.json")


if __name__ == "__main__":
    main()
