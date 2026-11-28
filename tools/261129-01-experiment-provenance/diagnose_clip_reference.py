"""Compare pre-streaming and current CLIP scene split on the exact same ARM64 input/model."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VIDEO = ROOT / "docs/reports/261118-04-experiment-fight/fight.mp4"
REFERENCE = ROOT / "docs/reports/261118-04-experiment-fight/result.json"
REPORT_DIR = ROOT / "docs/reports/261129-01-experiment-provenance"
sys.path.insert(0, str(ROOT / "tools/261124-02-quantization-experiments/harness"))
from run_pipeline import LOCK, acquire_lock

CODE = r'''
import hashlib, json, os, platform, sys, time
from pathlib import Path
import cv2, torch, transformers
from transformers import CLIPModel, CLIPProcessor
from huggingface_hub import hf_hub_download
from shot_split.config import MODEL_NAME
from shot_split import detector as D
video = Path(sys.argv[1])
reference = json.loads(Path(sys.argv[2]).read_text())
t0 = time.perf_counter()
processor = CLIPProcessor.from_pretrained(MODEL_NAME, local_files_only=True)
model = CLIPModel.from_pretrained(MODEL_NAME, local_files_only=True).eval()
device = torch.device('cpu')
model.to(device)
load_s = time.perf_counter() - t0
revision = getattr(model.config, '_commit_hash', None)
weight = hf_hub_download(MODEL_NAME, 'pytorch_model.bin', revision=revision, local_files_only=True)
snapshot_revision = Path(weight).parent.name
def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for block in iter(lambda:f.read(1<<20),b''): h.update(block)
 return h.hexdigest()
started = time.perf_counter()
if sys.argv[3] == 'legacy':
 frames, histograms, timestamps, duration, fps = D.extract_frames(str(video))
 embeddings = D.extract_embeddings(frames, model, processor, device)
 candidates = D.detect_changes(embeddings, histograms, timestamps)
else:
 candidates, duration, fps = D.detect_video_changes(str(video), model, processor, device)
cuts = D.refine_candidates(D.merge_nearby_candidates(candidates), str(video), fps, duration)
process_s = time.perf_counter() - started
ref_cuts = [round(s['start_ms']/1000,4) for s in reference['shots'][1:]]
cap=cv2.VideoCapture(str(video)); frame_count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); cap.release()
print('RESULT='+json.dumps({'path':sys.argv[3], 'cut_times_s':[round(float(x['timestamp']),4) for x in cuts],
 'cut_records':[{k:round(float(x[k]),4) if isinstance(x.get(k),(int,float)) else x.get(k)
                 for k in ('coarse_timestamp','timestamp','change_score','refinement_score','cosine_similarity',
                           'histogram_distance','refinement_frames_checked')} for x in cuts],
 'reference_cut_times_s':ref_cuts,'frame_count':frame_count,'fps':fps,'duration_s':duration,
 'input_sha256':sha(video),'model':MODEL_NAME,'model_revision':revision or snapshot_revision,'model_weights_sha256':sha(weight),
 'python':platform.python_version(),'machine':platform.machine(),'torch':torch.__version__,
 'opencv':cv2.__version__,'transformers':transformers.__version__,
 'host_load_1m_before':os.getloadavg()[0],'load_s':load_s,'process_s':process_s},allow_nan=False),flush=True)
'''


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def wait_for_load():
    deadline = time.time() + 7200
    while os.getloadavg()[0] >= 6:
        if time.time() >= deadline:
            raise TimeoutError("host 1-minute load stayed >= 6 for two hours")
        time.sleep(30)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", type=Path, default=ROOT / ".venv/bin/python")
    parser.add_argument("--output", type=Path, default=REPORT_DIR / "clip-reference-diagnostic.json")
    args = parser.parse_args()
    python_path = Path(os.path.abspath(args.python))
    output = args.output.resolve()
    log_path = output.with_suffix(".log")
    assert VIDEO.is_file() and REFERENCE.is_file() and not output.exists() and python_path.is_file()
    archive = subprocess.run(["git", "archive", "--format=tar", "1cf4367^", "shot_split"],
                             cwd=ROOT, check=True, capture_output=True).stdout
    with tempfile.TemporaryDirectory(prefix="clip-legacy-") as temp:
        old_root = Path(temp)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(old_root, filter="data")
        jobs = [("legacy", old_root), ("current", ROOT)]
        records = []
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8", buffering=1) as log:
            wait_for_load()
            acquire_lock(timeout_s=300)
            try:
                for name, code_root in jobs:
                    env = os.environ.copy()
                    env.update({"PYTHONPATH": str(code_root), "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                                "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2"})
                    command = [str(python_path), "-u", "-c", CODE,
                               str(VIDEO), str(REFERENCE), name]
                    result = subprocess.run(command, cwd=code_root, env=env, capture_output=True, text=True, timeout=1800)
                    log.write(result.stdout + result.stderr)
                    if result.returncode:
                        raise RuntimeError(f"{name} replay exited {result.returncode}; see {log_path}")
                    line = next((line[7:] for line in result.stdout.splitlines() if line.startswith("RESULT=")), None)
                    assert line, f"{name} replay did not emit a result"
                    records.append(json.loads(line))
            finally:
                shutil.rmtree(LOCK, ignore_errors=True)
    old, current = records
    assert old["input_sha256"] == current["input_sha256"] == digest(VIDEO)
    assert old["model_revision"] == current["model_revision"]
    assert old["model_weights_sha256"] == current["model_weights_sha256"]
    assert old["machine"] == current["machine"] == "arm64"
    ref = old["reference_cut_times_s"]
    verdict = ("implementation_change_reproduces_reference" if old["cut_times_s"] == ref and current["cut_times_s"] != ref
               else "cause_not_isolated_by_legacy_vs_current_replay")
    report = {"question": "Why did the old reference have 12 cuts while B2.0 produced 14?",
              "reference_result": str(REFERENCE.relative_to(ROOT)), "legacy_commit": "1cf4367^",
              "python_executable": str(python_path),
              "current_head": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
              "shared_input_sha256": old["input_sha256"], "shared_model_revision": old["model_revision"],
              "shared_model_weights_sha256": old["model_weights_sha256"], "runs": records,
              "verdict": verdict, "reference_cut_count": len(ref),
              "legacy_cut_count": len(old["cut_times_s"]), "current_cut_count": len(current["cut_times_s"])}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "verdict": verdict,
                      "legacy_cuts": report["legacy_cut_count"], "current_cuts": report["current_cut_count"]}))


if __name__ == "__main__":
    main()
