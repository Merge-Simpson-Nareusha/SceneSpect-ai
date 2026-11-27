"""Fusion 파이프라인 1회 측정 (일회성 컨테이너, CPU 한도 4, 측정 락).
  python run_pipeline.py --exp-id A0 --variant fp32 --input pilot-5min [--run N] [--dry-run]
--dry-run: 락·컨테이너 없이 명령·지문·JSON 틀만 출력. 레시피는 RUN-RECIPE.md."""
import argparse, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent / "env")]
from env_fingerprint import fingerprint, THREAD_KEYS  # noqa: E402
from validate_result import validate  # noqa: E402

CFG = json.loads((HERE.parent / "config.json").read_text(encoding="utf-8"))
RESULTS = ROOT / CFG["results_dir"] / "results"
LOCK = ROOT / "runs/quantization/measure.lock"
MODELS = ROOT / "gpu-bundle/multimodal-fusion/models"  # .env 의 FUSION_MODEL_DIR 과 동일
CACHE_VOL = "merge-simpson_model-cache"  # 기준선 워커가 쓰던 볼륨, 읽기 전용 마운트
IMAGE = "fusion-api:local"


def container_cmd(name, video, out_dir, cpus, extra_args=(), wrap=None, extra_env=None, video_mode="bind",
                  network="none", hardening=True, cache_mode="ro"):
    """wrap: harness/<wrap>.py 를 fusion.run 대신 실행(래퍼는 /out/result.json 에 performance 를 씀).
    video_mode copy: 영상을 바인드 마운트 대신 컨테이너 tmpfs(/input)로 복사한 뒤 실행(기준선은 볼륨 위 파일을 읽었다).
    cache_mode tmpfs: 읽기 전용 볼륨의 huggingface 캐시를 tmpfs로 복사해 HF_HOME 으로 사용."""
    env = {k: str(cpus) for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "TF_NUM_INTRAOP_THREADS")}
    env |= {"TF_NUM_INTEROP_THREADS": "1", "FUSION_REQUIRE_CUDA": "0", "WHISPER_DEVICE": "cpu", "WHISPER_COMPUTE_TYPE": "int8",
            "HF_HOME": "/cache/huggingface", "TFHUB_CACHE_DIR": "/cache/tfhub", "FUSION_DATA_DIR": "/data",
            "FUSION_CHECKPOINT": "/models/r2plus1d18/best_randomsplit.pt",
            # Wave 2c 수정: --network none 에서 HF 허브 조회가 이름 해석 실패 → 5회 재시도(1+2+4+8+8초)×3회 ≈ 69초 대기.
            # 오프라인을 명시해 재시도를 없앤다(캐시된 가중치만 사용, 다운로드 없음). 격리 결과는 SCENE-SPLIT-ISOLATION.md
            "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    if cache_mode == "tmpfs":
        env["HF_HOME"] = "/hfcopy/huggingface"
    env |= extra_env or {}
    cmd = ["docker", "run", "--rm", "--name", name, "--label", "com.docker.compose.project=quant45",
           "--platform", "linux/amd64", f"--cpus={cpus}"]
    if hardening:
        cmd += ["--cap-drop", "ALL", "--security-opt", "no-new-privileges:true"]
    cmd += ["--network", network]  # 기본 none: 오프라인, 가중치가 캐시에 없으면 다운로드 대신 실패한다
    for k, v in env.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += ["-v", f"{MODELS}:/models:ro", "-v", f"{CACHE_VOL}:/cache:ro", "-v", f"{CACHE_VOL}:/app/speech/work:ro",
            "--tmpfs", "/work:size=3g,uid=10001", "-v", f"{HERE}:/harness:ro", "-v", f"{out_dir}:/out"]
    pre = []
    if video_mode == "copy":
        cmd += ["--tmpfs", "/input:size=300m,uid=10001", "-v", f"{video}:/vsrc/video.mp4:ro"]
        pre.append("cp /vsrc/video.mp4 /input/video.mp4")
    else:
        cmd += ["-v", f"{video}:/input/video.mp4:ro"]
    if cache_mode == "tmpfs":
        cmd += ["--tmpfs", "/hfcopy:size=2g,uid=10001"]
        pre.append("cp -r /cache/huggingface /hfcopy/huggingface")
    run = (["python", f"/harness/{wrap}.py", "/input/video.mp4", "--out", "/out/result.json", "--work", "/work"] if wrap else
           ["python", "-m", "fusion.run", "/input/video.mp4", "--ckpt", "/models/r2plus1d18/best_randomsplit.pt",
            "--out", "/out/result.json", "--work", "/work"]) + list(extra_args)
    if pre:
        run = ["sh", "-c", "set -e; " + "; ".join(pre) + "; exec \"$@\"", "sh", *run]
    cmd += [IMAGE, *run]
    return cmd, env


def load_logger(path, stop, t0, interval=10):
    """측정 중 호스트 load average(1/5/15분)를 interval초마다 기록."""
    with open(path, "w") as f:
        while not stop.is_set():
            f.write(f"{time.time() - t0:.0f}s\t" + " ".join(f"{x:.2f}" for x in os.getloadavg()) + "\n")
            f.flush()
            stop.wait(interval)


def mib(s):
    m = re.match(r"([\d.]+)\s*([KMG]i?B)", s)
    return float(m[1]) * {"K": 1 / 1024, "M": 1, "G": 1024}[m[2][0]] if m else None


def sample_stats(name, stop, cpu, mem, t0):
    while not stop.is_set():
        out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}|{{.MemUsage}}", name],
                             capture_output=True, text=True).stdout.strip()
        if "|" in out:
            c, m = out.split("|")
            t = round(time.time() - t0, 2)
            cpu.append([t, float(c.rstrip("%"))])
            mem.append([t, mib(m.split("/")[0].strip())])
        stop.wait(1)


def acquire_lock(timeout_s=1800):
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    end = time.time() + timeout_s
    while True:
        try:
            LOCK.mkdir()
            (LOCK / "owner").write_text(f"pid={os.getpid()} at={time.time()}\n")
            return
        except FileExistsError:
            if time.time() > end:
                sys.exit("측정 락 30분 대기 초과: 중단하고 조정자에게 보고")  # ponytail: stale 락 자동 회수 없음
            time.sleep(10)


def next_run(prefix):
    n = 1
    while (RESULTS / f"{prefix}-r{n:02d}.json").exists():
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp-id", required=True)
    ap.add_argument("--variant", default="fp32")
    ap.add_argument("--input", choices=["pilot-5min", "fight-30s"], required=True)
    ap.add_argument("--run", type=int)
    ap.add_argument("--cache", choices=["cold", "warm"])
    ap.add_argument("--cpus", type=float, default=CFG["cpu_limit"])
    ap.add_argument("--notes", default="")
    ap.add_argument("--module", default="pipeline")
    ap.add_argument("--wrap", help="harness/<wrap>.py 를 fusion.run 대신 실행")
    ap.add_argument("--env", action="append", default=[], help="K=V 추가 환경변수(반복 가능)")
    ap.add_argument("--video-mode", choices=["bind", "copy"], default="bind")
    ap.add_argument("--cache-mode", choices=["ro", "tmpfs"], default="ro")
    ap.add_argument("--network", default="none")
    ap.add_argument("--no-hardening", action="store_true", help="cap-drop·no-new-privileges 제거(격리 실험용)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("fusion_args", nargs="*", help="-- 뒤의 값은 fusion.run 에 전달")
    a = ap.parse_args()
    if a.wrap == "wrap_module":
        if a.module == "pipeline":
            ap.error("--wrap wrap_module requires --module")
        a.fusion_args += ["--module", a.module]
    a.extra_env = dict(e.split('=', 1) for e in a.env)
    ckw = dict(wrap=a.wrap, extra_env=a.extra_env, video_mode=a.video_mode, network=a.network,
               hardening=not a.no_hardening, cache_mode=a.cache_mode)

    prefix = f"{a.exp_id}-{a.variant}-{a.input}"
    run = a.run or next_run(prefix)
    path = RESULTS / f"{prefix}-r{run:02d}.json"
    if path.exists():
        sys.exit(f"이미 존재(덮어쓰기 금지): {path}")
    video = ROOT / CFG["inputs"][a.input]["path"]
    name = f"quant45-{a.exp_id.lower()}-{a.input}-r{run:02d}".replace(".", "")
    out_dir = RESULTS / f"_raw/{prefix}-r{run:02d}"
    cmd, env = container_cmd(name, video, out_dir, a.cpus, a.fusion_args, **ckw)
    doc = {"exp_id": a.exp_id, "module": a.module, "variant": a.variant, "run": run, "input": a.input,
           "cpu_limit": a.cpus, "env": "local-amd64", "metrics": {}}
    if a.cache:
        doc["cache"] = a.cache

    if a.dry_run:
        print("# DRY-RUN: 컨테이너·락 없음")
        print("lock     :", LOCK, "(mkdir 획득 / rmdir 해제)")
        print("command  :", " ".join(cmd))
        print("result   :", path)
        doc["env_fingerprint"] = fingerprint(thread_env=env)
        print(json.dumps(doc, indent=2, ensure_ascii=False))
        print("video exists:", video.exists(), "| models exist:", MODELS.exists())
        return

    acquire_lock()
    try:
        run = a.run or next_run(prefix)
        path = RESULTS / f"{prefix}-r{run:02d}.json"
        if path.exists():
            sys.exit(f"이미 존재(덮어쓰기 금지): {path}")
        name = f"quant45-{a.exp_id.lower()}-{a.input}-r{run:02d}".replace(".", "")
        out_dir = RESULTS / f"_raw/{prefix}-r{run:02d}"
        cmd, env = container_cmd(name, video, out_dir, a.cpus, a.fusion_args, **ckw)
        doc = {"exp_id": a.exp_id, "module": a.module, "variant": a.variant, "run": run, "input": a.input,
               "cpu_limit": a.cpus, "env": "local-amd64", "metrics": {}}
        if a.cache:
            doc["cache"] = a.cache
        out_dir.mkdir(parents=True, exist_ok=True)
        out_dir.chmod(0o777)  # 컨테이너 사용자(uid 10001)가 쓰도록
        doc["env_fingerprint"] = fingerprint(thread_env=env, with_libs=True, lock_held=True)
        cpu, mem, stop, t0 = [], [], threading.Event(), time.time()
        th = threading.Thread(target=sample_stats, args=(name, stop, cpu, mem, t0))
        th.start()
        lth = threading.Thread(target=load_logger, args=(out_dir / "load.log", stop, t0))
        lth.start()
        with (out_dir / "container.log").open("w") as log:
            rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
        stop.set(); th.join(); lth.join()
        wall = round(time.time() - t0, 2)
        if rc:
            sys.exit(f"컨테이너 실패 rc={rc}: {out_dir}/container.log (결과 JSON 미생성)")
        res = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
        perf = res.get("performance", {})
        m = doc["metrics"] = {"wall_s": wall, "cpu_series": cpu, "mem_series": [x for x in mem if x[1] is not None]}
        m["elapsed_s"] = perf.get("elapsed_ms", 0) / 1000 or wall
        m["stage_s"] = {k: v["elapsed_ms"] / 1000 for k, v in perf.get("stages", {}).items()}
        for k in ("rss_peak_mib", "stage_detail_s"):  # 래퍼가 쓰는 추가 지표
            if k in res:
                m[k] = res[k]
        if m["mem_series"]:
            m["cgroup_peak_mib"] = max(x[1] for x in m["mem_series"])  # docker stats 1초 샘플의 최대(순간 피크는 놓칠 수 있음)
        doc["notes"] = f"load_1m={doc['env_fingerprint']['host_load_1m']}; docker ps={doc['env_fingerprint']['docker_ps']}. {a.notes}"
        errs = validate(doc)
        if errs:
            sys.exit("스키마 위반: " + "; ".join(errs))
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
        print("saved", path)
    finally:
        shutil.rmtree(LOCK, ignore_errors=True)


if __name__ == "__main__":
    main()
