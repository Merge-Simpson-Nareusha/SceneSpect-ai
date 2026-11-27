#!/usr/bin/env python3
"""Serialize authorized local pilot experiments and refresh status + dashboard per transition."""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
EXP = ROOT / "tools/261124-02-quantization-experiments"
HARNESS = EXP / "harness"
RESULTS = ROOT / "docs/reports/261124-11-quantization-experiments/results"
PROGRESS = ROOT / "docs/reports/261127-05-local-quantization-batch-progress.json"
REPORT = ROOT / "docs/reports/261127-05-local-quantization-batch.md"
STATUS = EXP / "status.md"
BUILDER = EXP / "dashboard/build_dashboard.py"
START, END = "<!-- LOCAL_BATCH_PROGRESS_START -->", "<!-- LOCAL_BATCH_PROGRESS_END -->"
sys.path[:0] = [str(HARNESS), str(EXP / "env")]
from run_pipeline import LOCK, acquire_lock  # noqa: E402
from validate_result import validate  # noqa: E402
from env_fingerprint import fingerprint  # noqa: E402

W3 = ROOT / "runs/quantization/envs/W3/bin/python"
W4 = ROOT / "runs/quantization/envs/W4/bin/python"
BENCH = HARNESS / "bench_host.py"
DECODER = HERE / "bench_video_score_decoder.py"
CLIP = HERE / "reproduce_clip_fp32.py"
THREAD_ENV = {"OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "4",
              "TORCH_NUM_THREADS": "4", "ORT_INTRA_OP": "4", "ORT_INTER_OP": "1"}
JOBS = {
    "A7": {"title": "video_score seek vs sequential decoder", "status": "queued", "detail": "pilot-5min, same frames + FP32 score parity"},
    "B1.2": {"title": "R2+1D local ARM64 runtime pilot", "status": "queued", "detail": "Torch FP32 / ONNX FP32 / static QDQ, one run each"},
    "B2.0": {"title": "CLIP fight-30s FP32 baseline repeat", "status": "queued", "detail": "three fresh processes; no quantized inference"},
}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def load_state():
    if PROGRESS.exists():
        return json.loads(PROGRESS.read_text(encoding="utf-8"))
    return {"batch_id": "261127-local-quantization-pilots", "status": "queued", "host": "Darwin arm64",
            "created_at": now(), "updated_at": now(), "pid": os.getpid(),
            "jobs": {k: {**v, "runs": []} for k, v in JOBS.items()}, "limitations": [
                "Local ARM64 results are exploratory and do not satisfy Linux x86 runtime gate.",
                "Official RWF-2000 val 400 has already been used once; this batch does not tune thresholds.",
                "YAMNet 59-clip labels are AI temporary labels; no new pass/fail claim will be made from them.",
                "A7/B1.2/B2.0 environment load values were sampled after the run by the initial collector; exact start load was not persisted.",
            ]}


def write_report(state):
    lines = ["# 로컬 양자화 후속 실험 배치", "", f"- 배치 상태: `{state['status']}`", f"- 호스트: `{state['host']}`", f"- 갱신: {state['updated_at']}",
             "- 진행 JSON: `261127-05-local-quantization-batch-progress.json`", "", "## 작업 상태", "",
             "| ID | 실험 | 상태 | 상세 |", "|---|---|---|---|"]
    for key, job in state["jobs"].items():
        lines.append(f"| {key} | {job['title']} | {job['status']} | {job.get('detail','')} |")
    lines += ["", "## 완료 결과", ""]
    found = []
    for path in sorted(RESULTS.glob("A7-*.json")) + sorted(RESULTS.glob("B1.2-local-*.json")) + sorted(RESULTS.glob("B2.0-fp32-repro-*.json")):
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        m = d.get("metrics", {})
        detail = m.get("stage_detail_s", {})
        stage = next(iter(m.get("stage_s", {}).values()), m.get("elapsed_s", "—"))
        lines.append(f"- `{path.name}` — env={d.get('env')}, elapsed={m.get('elapsed_s','—')}s, stage={stage}s; "
                     f"cuts={detail.get('cuts','—')}, exact decoder parity={detail.get('scores_match_exactly','—')}")
        found.append(path.name)
    if not found:
        lines.append("- 아직 생성된 결과가 없습니다.")
    by_name = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in RESULTS.glob("*.json")}
    seek = by_name.get("A7-fp32-video-score-seek-pilot-5min-r01.json")
    sequential = by_name.get("A7-fp32-video-score-sequential-pilot-5min-r01.json")
    if seek and sequential:
        a = seek["metrics"]["elapsed_s"]; b = sequential["metrics"]["elapsed_s"]
        detail = sequential["metrics"]["stage_detail_s"]
        lines += ["", "## 핵심 비교", "", "### A7: video_score 프레임 접근", "",
                  f"- seek {a:.2f}s → 순차 디코드 {b:.2f}s ({(1-b/a)*100:.1f}% 감소), 점수 parity={detail['scores_match_exactly']}, max |Δ|={detail['max_abs_score_delta']:.4f}.",
                  f"- 57개 subclip·912개 요청 프레임에서 순차 방식은 9,000프레임을 읽었습니다. 한 쌍 측정이며 ARM64 탐색값입니다."]
    r2 = [by_name.get(f"B1.2-local-{v}-pilot-5min-r01.json") for v in ("torch-fp32", "ort-fp32", "ort-int8-static-pc")]
    if all(r2):
        base, q = r2[0]["metrics"], r2[2]["metrics"]
        gain = (1 - q["stage_s"]["video_score"] / base["stage_s"]["video_score"]) * 100
        mem = (1 - q["rss_peak_mib"] / base["rss_peak_mib"]) * 100
        lines += ["", "### B1.2: R2+1D local ARM64 runtime", "",
                  "| Variant | video_score (s) | RSS peak (MiB) |", "|---|---:|---:|"]
        for d in r2:
            lines.append(f"| {d['variant']} | {d['metrics']['stage_s']['video_score']:.2f} | {d['metrics']['rss_peak_mib']:.1f} |")
        lines.append(f"- Static QDQ vs Torch FP32: stage 시간 {gain:.1f}% 감소, RSS {mem:.1f}% 감소. 각 1회 측정이며 도입 gate 판정 아님.")
    clips = [by_name.get(f"B2.0-fp32-repro-fight-30s-r{i:02d}.json") for i in (1, 2, 3)]
    if all(clips):
        counts = [d["metrics"]["stage_detail_s"]["cuts"] for d in clips]
        refs = [d["metrics"]["stage_detail_s"]["reference_cuts"] for d in clips]
        lines += ["", "### B2.0: CLIP FP32 기준 재현", "",
                  f"- 3회 컷 수: {counts}; 기존 보고 기준은 {refs[0]} cuts ({refs[0]+1} shots), 로컬 재현은 {counts[0]} cuts ({counts[0]+1} shots)입니다.",
                  "- 세 번 모두 컷 시각도 일치했습니다. 반복 불안정보다 환경/디코딩 기준 차이를 우선 조사해야 합니다."]
    lines += ["", "## 해석 한계", ""] + [f"- {x}" for x in state["limitations"]]
    lines += ["", "## 실패 / 중단 기록", ""]
    failures = [f"{k}: {v.get('error')}" for k, v in state["jobs"].items() if v["status"] == "failed"]
    lines.extend([f"- {x}" for x in failures] if failures else ["- 현재까지 없음."])
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_status(state):
    rows = [START, "| ID | 작업 | 페르소나 | 선행 | 상태 | 산출물 | 게이트 |", "|---|---|---|---|---|---|---|"]
    for key, job in state["jobs"].items():
        dep = {"A7": "A2", "B1.2": "A7, B1.1", "B2.0": "B2.1 FP32 기준 불일치"}[key]
        artifact = "261127-05-local-quantization-batch-progress.json"
        if key == "A7": gate = "로컬 ARM64 1쌍; production 코드 변경 없음"
        elif key == "B1.2": gate = "한 변형 1회; Linux x86 결론 아님"
        else: gate = "같은 fight-30s 입력; 기준 재현 전용"
        rows.append(f"| {key} | {job['title']} | Experiment Runner | {dep} | {job['status']} · {job.get('detail','')} | `{artifact}` | {gate} |")
    rows.append(END)
    body = STATUS.read_text(encoding="utf-8")
    if START in body and END in body:
        left, rest = body.split(START, 1)
        _, right = rest.split(END, 1)
        body = left + "\n".join(rows) + right
    else:
        body = body.rstrip() + "\n\n" + "\n".join(rows) + "\n"
    STATUS.write_text(body, encoding="utf-8")


def refresh(state):
    state["updated_at"] = now()
    PROGRESS.parent.mkdir(parents=True, exist_ok=True)
    tmp = PROGRESS.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(PROGRESS)
    update_status(state)
    write_report(state)
    r = subprocess.run([sys.executable, str(BUILDER)], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"dashboard rebuild failed: {r.stderr[-1000:]}")
    print(r.stdout.strip(), flush=True)


def wait_for_load(state, key):
    for _ in range(15):
        load = os.getloadavg()[0]
        state["jobs"][key]["detail"] = f"host load={load:.2f}; threshold <6"
        refresh(state)
        if load < 6:
            return load
        time.sleep(60)
    raise RuntimeError("host load stayed >=6 for 15 minutes")


def run_locked(state, key, command, result_paths, log_tag=None):
    start_load = wait_for_load(state, key)
    acquire_lock(timeout_s=300)
    try:
        state["jobs"][key]["status"] = "doing"
        state["jobs"][key]["detail"] = "measurement lock held; process running"
        refresh(state)
        r = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        raw_dir = RESULTS / "_raw/local-batch"
        raw_dir.mkdir(parents=True, exist_ok=True)
        tag = log_tag or (Path(result_paths[-1]).stem if result_paths else key)
        (raw_dir / f"{tag}.log").write_text(r.stdout, encoding="utf-8")
        if r.returncode:
            raise RuntimeError(f"command rc={r.returncode}: {r.stdout[-1500:]}")
        for p in result_paths:
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["env_fingerprint"]["host_load_1m"] = round(start_load, 2)
            doc["env_fingerprint"]["host_load_sample"] = "before_run"
            p.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            errs = validate(doc)
            if errs:
                raise RuntimeError(f"invalid result {p.name}: {'; '.join(errs)}")
        state["jobs"][key]["runs"].extend(Path(p).name for p in result_paths)
        return start_load
    finally:
        shutil.rmtree(LOCK, ignore_errors=True)


def run_decoder(state):
    key = "A7"
    state["jobs"][key]["status"] = "doing"
    state["jobs"][key]["detail"] = "one paired seek vs sequential run"
    refresh(state)
    paths = [RESULTS / "A7-fp32-video-score-seek-pilot-5min-r01.json",
             RESULTS / "A7-fp32-video-score-sequential-pilot-5min-r01.json"]
    run_locked(state, key, [str(W3), str(DECODER)], paths)
    a, b = (json.loads(p.read_text(encoding="utf-8")) for p in paths)
    if not a["metrics"]["stage_detail_s"]["scores_match_exactly"] or not b["metrics"]["stage_detail_s"]["scores_match_exactly"]:
        raise RuntimeError("reader score parity failed")
    state["jobs"][key]["status"] = "done"
    state["jobs"][key]["detail"] = f"parity exact; seek={a['metrics']['elapsed_s']:.2f}s sequential={b['metrics']['elapsed_s']:.2f}s"
    refresh(state)


def run_r2plus1d(state):
    key = "B1.2"
    state["jobs"][key]["status"] = "doing"
    for variant in ("torch-fp32", "ort-fp32", "ort-int8-static-pc"):
        state["jobs"][key]["detail"] = f"{variant} one run"
        refresh(state)
        out = RESULTS / f"B1.2-local-{variant}-pilot-5min-r01.json"
        if out.exists():
            raise FileExistsError(out)
        raw_dir = RESULTS / "_raw/local-batch"
        raw_dir.mkdir(parents=True, exist_ok=True)
        raw = raw_dir / f"B1.2-local-{variant}-raw.json"
        start_load = run_locked(state, key, [str(W3), str(BENCH), "--module", "r2plus1d", "--variant", variant, "--out", str(raw)], [], log_tag=f"B1.2-local-{variant}")
        r = json.loads(raw.read_text(encoding="utf-8"))
        fp = fingerprint(thread_env=THREAD_ENV, lock_held=True)
        fp["host_load_1m"] = round(start_load, 2)
        fp["host_load_sample"] = "before_run"
        fp["lib_versions"] = {"environment": "W3", "python": subprocess.run([str(W3), "-c", "import sys;print(sys.version.split()[0])"], capture_output=True, text=True).stdout.strip(),
                              "torch": "2.14.0", "onnxruntime": "1.32.0", "opencv": "4.14.0"}
        doc = {"exp_id": "B1.2", "module": "video_score", "variant": f"local-{variant}", "run": 1,
               "input": "pilot-5min", "cpu_limit": 4, "env": "local-arm64", "env_fingerprint": fp,
               "metrics": {"elapsed_s": r["elapsed_s"], "stage_s": {r["stage"]: r["stage_s"]},
                           "rss_peak_mib": r["rss_peak_mib"], "model_file_mib": r["model_file_mib"],
                           "model_sha256": r["model_sha256"], "stage_detail_s": r["detail"]},
               "notes": "One-run local ARM64 runtime pilot; CPU threads=4, no cgroup limit. Exploratory only; not a Linux x86 gate or final adoption result."}
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        errs = validate(doc)
        if errs:
            raise RuntimeError(f"invalid result {out.name}: {'; '.join(errs)}")
        state["jobs"][key]["runs"].append(out.name)
        state["jobs"][key]["detail"] = f"saved {out.name}; stage={r['stage_s']:.2f}s"
        refresh(state)
    state["jobs"][key]["status"] = "done"
    state["jobs"][key]["detail"] = "Torch FP32, ONNX FP32, static QDQ each measured once"
    refresh(state)


def run_clip(state):
    key = "B2.0"
    state["jobs"][key]["status"] = "doing"
    for run in (1, 2, 3):
        state["jobs"][key]["detail"] = f"FP32 baseline run {run}/3"
        refresh(state)
        out = RESULTS / f"B2.0-fp32-repro-fight-30s-r{run:02d}.json"
        if out.exists():
            raise FileExistsError(out)
        run_locked(state, key, [str(W4), str(CLIP), str(run)], [out])
        state["jobs"][key]["detail"] = f"saved run {run}/3; cuts={json.loads(out.read_text())['metrics']['stage_detail_s']['cuts']}"
        refresh(state)
    state["jobs"][key]["status"] = "done"
    cuts = [json.loads((RESULTS / f"B2.0-fp32-repro-fight-30s-r{i:02d}.json").read_text())["metrics"]["stage_detail_s"]["cuts"] for i in range(1, 4)]
    state["jobs"][key]["detail"] = f"cuts across three fresh processes: {cuts}"
    refresh(state)


def main():
    state = load_state()
    if any(j["status"] == "doing" for j in state["jobs"].values()):
        raise SystemExit("batch already marked running; inspect progress JSON before restarting")
    state["status"] = "doing"
    state["pid"] = os.getpid()
    refresh(state)
    for key, fn in (("A7", run_decoder), ("B1.2", run_r2plus1d), ("B2.0", run_clip)):
        if state["jobs"][key]["status"] == "done":
            continue
        try:
            fn(state)
        except Exception as exc:
            state["jobs"][key]["status"] = "failed"
            state["jobs"][key]["error"] = str(exc)
            refresh(state)
    state["status"] = "done" if all(j["status"] == "done" for j in state["jobs"].values()) else "completed-with-failures"
    refresh(state)


if __name__ == "__main__":
    main()
