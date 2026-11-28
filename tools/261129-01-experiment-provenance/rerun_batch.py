"""Serial background rerun for incomplete quantization provenance findings."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "docs/reports/261124-11-quantization-experiments/results"
REPORT = ROOT / "docs/reports/261129-01-experiment-provenance"
RUNNER = ROOT / "tools/261124-02-quantization-experiments/harness/run_pipeline.py"
EVALUATOR = ROOT / "tools/261128-02-quantization-labeled-video/evaluate_r2plus1d.py"
MANIFEST = ROOT / "data/261129-01-experiment-provenance/rwf2000-official-val.csv"
DATASET = ROOT / "data/rwf2000/extracted/RWF-2000/val"
OUTPUT = REPORT / "rwf2000-official-val-rerun.json"
LOG = REPORT / "rerun-batch.log"
STATUS = REPORT / "rerun-batch-status.json"


def load_average():
    return os.getloadavg()[0]


def wait_for_quiet_host():
    deadline = time.time() + 7200
    while load_average() >= 6:
        if time.time() >= deadline:
            raise TimeoutError("host 1-minute load stayed >= 6 for two hours")
        time.sleep(30)


def check_fingerprint(path):
    result = json.loads(path.read_text(encoding="utf-8"))
    fp = result.get("env_fingerprint", {})
    required = ("git_head", "branch", "image_id", "lib_versions", "thread_env", "host_load_1m", "timestamp")
    missing = [key for key in required if key not in fp or fp[key] in (None, "", "unknown")]
    assert not missing, f"incomplete env_fingerprint in {path}: {missing}"
    assert fp["image_id"].startswith("sha256:"), f"image digest missing in {path}"


def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    assert MANIFEST.is_file() and DATASET.is_dir()
    jobs = []
    for run in range(1, 4):
        jobs.extend([
            ("A0c", [sys.executable, str(RUNNER), "--exp-id", "A0c", "--variant", "fp32", "--input", "pilot-5min", "--run", str(run), "--notes", "provenance rerun; same-host serialized batch"], "A0c"),
            ("A1c-scene_split", [sys.executable, str(RUNNER), "--exp-id", "A1cS", "--variant", "fp32", "--input", "pilot-5min", "--run", str(run), "--wrap", "wrap_scene_split", "--notes", "provenance rerun; same-host serialized batch"], "A1cS"),
            ("A1c-audio_events", [sys.executable, str(RUNNER), "--exp-id", "A1cY", "--variant", "fp32", "--input", "pilot-5min", "--run", str(run), "--module", "audio_events", "--wrap", "wrap_module", "--notes", "provenance rerun; same-host serialized batch"], "A1cY"),
        ])
    jobs = [(name, command, RESULTS / f"{exp}-fp32-pilot-5min-r{run:02d}.json")
            for run in range(1, 4)
            for name, command, exp in jobs[(run-1)*3:run*3]]
    expected = [result for _, _, result in jobs]
    for path in expected:
        if path.exists(): check_fingerprint(path)

    completed = [path for path in expected if path.exists()]
    with LOG.open("a", encoding="utf-8", buffering=1) as log:
        def record(message):
            line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}"
            print(line, flush=True)
            log.write(line + "\n")

        STATUS.write_text(json.dumps({"state": "running", "started": time.time(),
                                      "completed": [str(p.relative_to(ROOT)) for p in completed]}, indent=2))
        for index, (name, command, result_path) in enumerate(jobs, 1):
            if result_path.exists():
                continue
            wait_for_quiet_host()
            record(f"START {index}/{len(jobs)} {name}: {load_average():.2f}")
            rc = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
            if rc:
                raise RuntimeError(f"{name} exited {rc}; see {LOG}")
            assert result_path.exists(), f"{name} produced no summary JSON"
            check_fingerprint(result_path)
            completed.append(result_path)
            STATUS.write_text(json.dumps({"state": "running", "started": time.time(),
                                          "completed": [str(p.relative_to(ROOT)) for p in completed],
                                          "current": name}, indent=2))
            record(f"DONE {name}: {result_path.name}")

        wait_for_quiet_host()
        record(f"START RWF official val: {load_average():.2f}")
        if not OUTPUT.exists():
            env = os.environ.copy()
            env["QUANT_EXECUTION_PLATFORM"] = f"{os.uname().sysname} native {os.uname().machine}"
            rc = subprocess.run([str(ROOT / ".venv/bin/python"), "-u", str(EVALUATOR),
                                 "--manifest", str(MANIFEST), "--dataset-root", str(DATASET),
                                 "--output", str(OUTPUT)], cwd=ROOT, env=env,
                                stdout=log, stderr=subprocess.STDOUT).returncode
            if rc:
                raise RuntimeError(f"RWF evaluator exited {rc}; see {LOG}")
        evaluation = json.loads(OUTPUT.read_text(encoding="utf-8"))
        assert evaluation["rows"] == 400 and evaluation["successful"] == 400 and evaluation["failed"] == 0
        assert evaluation["labels"] == {"non_violent": 200, "violent": 200}
        assert evaluation["manifest_sha256"]
        completed.append(OUTPUT)
        STATUS.write_text(json.dumps({"state": "complete", "started": time.time(),
                                      "completed": [str(p.relative_to(ROOT)) for p in completed]}, indent=2))
        record("COMPLETE all timing reruns and RWF evaluation")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        REPORT.mkdir(parents=True, exist_ok=True)
        state = {"state": "failed", "time": time.time(), "error": f"{type(exc).__name__}: {exc}"}
        STATUS.write_text(json.dumps(state, indent=2))
        print(state["error"], file=sys.stderr, flush=True)
        raise
