#!/usr/bin/env python3
"""Run the same Fusion video with four Docker CPU limits and record timings."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


ROOT = Path(__file__).resolve().parents[1]
CONDITIONS = (1, 2, 4, 8)
DEFAULT_VIDEO = Path("gpu-bundle/multimodal-fusion/samples/videos/requirements-gpu.mp4")
DEFAULT_OUTPUT = Path("docs/reports/261118-02-fusion-cpu-allocation")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    video = (ROOT / args.video).resolve()
    output_dir = (ROOT / args.output_dir).resolve()
    if not video.is_file() or not video.is_relative_to(ROOT):
        raise SystemExit(f"Video must be an existing file inside the repository: {video}")
    if not output_dir.is_relative_to(ROOT):
        raise SystemExit(f"Output directory must be inside the repository: {output_dir}")

    assert CONDITIONS == (1, 2, 4, 8)
    output_dir.mkdir(parents=True, exist_ok=True)
    run_results = []
    for cpus in CONDITIONS:
        result_file = output_dir / f"cpu-{cpus}.json"
        work_dir = output_dir / f"work-{cpus}"
        env = os.environ.copy()
        env["FUSION_WORKER_CPUS"] = str(cpus)
        compose_config = json.loads(subprocess.check_output(
            ["docker", "compose", "config", "--format", "json"],
            cwd=ROOT, env=env, text=True,
        ))
        configured_cpus = float(compose_config["services"]["worker"]["cpus"])
        if configured_cpus != cpus:
            raise SystemExit(f"Expected worker CPU limit {cpus}, got {configured_cpus}")
        command = [
            "docker", "compose", "run", "--rm", "--no-deps",
            "--volume", f"{ROOT}:/bench:rw",
            "worker", "python", "-m", "fusion.run",
            f"/bench/{video.relative_to(ROOT)}",
            "--ckpt", "/models/r2plus1d18/best_randomsplit.pt",
            "--out", f"/bench/{result_file.relative_to(ROOT)}",
            "--work", f"/bench/{work_dir.relative_to(ROOT)}",
        ]
        print(f"[{cpus} CPU] Running Fusion on {video.name}...", flush=True)
        started = time.monotonic()
        try:
            completed = subprocess.run(command, cwd=ROOT, env=env, check=False)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
        elapsed = time.monotonic() - started
        entry = {
            "cpu_limit": cpus,
            "elapsed_seconds": round(elapsed, 3),
            "exit_code": completed.returncode,
            "status": "succeeded" if completed.returncode == 0 and result_file.is_file() else "failed",
            "result_file": str(result_file.relative_to(ROOT)),
        }
        if entry["status"] == "succeeded":
            result = json.loads(result_file.read_text(encoding="utf-8"))
            entry.update({
                "shots": len(result.get("shots", [])),
                "scored_windows": len(result.get("windows", [])),
                "decode_failed_windows": len(result.get("decode_failed_windows", [])),
                "audio_patches": len(result.get("audio_patches", [])),
                "events": len(result.get("events", [])),
            })
        run_results.append(entry)
        print(f"[{cpus} CPU] {entry['status']} in {elapsed:.1f}s", flush=True)

    summary = {
        "video": str(video.relative_to(ROOT)),
        "video_bytes": video.stat().st_size,
        "conditions": run_results,
        "note": "One run per CPU limit; same input and Docker image. Timing includes container startup and model loading.",
    }
    summary_file = output_dir / "summary.json"
    summary_file.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Summary: {summary_file.relative_to(ROOT)}")
    if any(result["status"] != "succeeded" for result in run_results):
        raise SystemExit("One or more CPU conditions failed; see summary.json")


if __name__ == "__main__":
    main()
