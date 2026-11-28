"""환경 지문 JSON 출력 (읽기 전용). python env_fingerprint.py [--with-libs]
--with-libs 는 일회성 컨테이너를 띄워 라이브러리 버전을 읽는다(측정 직전 run_pipeline 이 사용, 드라이런 제외)."""
import argparse, datetime, json, os, platform, subprocess, sys

IMAGE = "fusion-api:local"
THREAD_KEYS = ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
               "TF_NUM_INTRAOP_THREADS", "TF_NUM_INTEROP_THREADS"]
LIBS = ["torch", "torchvision", "numpy", "tensorflow", "faster_whisper", "ctranslate2", "open_clip", "onnxruntime"]


def sh(*cmd, timeout=60):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def lib_versions(image=IMAGE):
    code = ("import importlib.metadata as m,json;o={}\nfor n in %r:\n try:o[n]=m.version(n.replace('_','-'))\n"
            " except m.PackageNotFoundError:o[n]='not_installed'\n"
            " except Exception as e:o[n]='unavailable:'+type(e).__name__\nprint(json.dumps(o))" % LIBS)
    out = sh("docker", "run", "--rm", "--platform", "linux/amd64", "--network", "none", "--entrypoint", "python",
             image, "-c", code, timeout=180)
    return json.loads(out) if out else {"error": "unavailable"}


def fingerprint(thread_env=None, with_libs=False, lock_held=False):
    return {
        "git_head": sh("git", "rev-parse", "HEAD"),
        "branch": sh("git", "rev-parse", "--abbrev-ref", "HEAD"),
        "image_id": sh("docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"),
        "lib_versions": lib_versions() if with_libs else {"host_python": platform.python_version()},
        "thread_env": thread_env if thread_env is not None else {k: os.environ.get(k) for k in THREAD_KEYS},
        "host_load_1m": round(os.getloadavg()[0], 2),
        "docker_ps": (sh("docker", "ps", "--format", "{{.Names}}") or "").splitlines(),
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "measure_lock_held": lock_held,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-libs", action="store_true")
    json.dump(fingerprint(with_libs=ap.parse_args().with_libs), sys.stdout, indent=2, ensure_ascii=False)
    print()
