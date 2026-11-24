"""결과 JSON 검증 + 기준선 변환.
  python validate_result.py FILE.json [...]          # 스키마 검증, 실패 시 종료코드 1
  python validate_result.py --import-baseline SUMMARY.json OUT.json   # pilot summary.json -> A0 형식
jsonschema 가 없으면 필수키·enum 수동 검증으로 대체한다."""
import json, sys
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "schema" / "result.schema.json"


def validate(doc):
    """오류 문자열 리스트(비어 있으면 통과)."""
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    try:
        import jsonschema
        v = jsonschema.Draft202012Validator(schema)
        return [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in v.iter_errors(doc)]
    except ImportError:  # ponytail: 최상위 키·enum·fingerprint 필수키만 검사. 중첩 타입은 jsonschema 설치 시 검사
        errs = [f"missing: {k}" for k in schema["required"] if k not in doc]
        for k, p in schema["properties"].items():
            if k in doc and "enum" in p and doc[k] not in p["enum"]:
                errs.append(f"{k}: {doc[k]!r} not in {p['enum']}")
        fp = doc.get("env_fingerprint", {})
        errs += [f"env_fingerprint missing: {k}" for k in schema["properties"]["env_fingerprint"]["required"] if k not in fp]
        return errs


def _mib(s):
    n = float(s.rstrip("GMKiB"))
    return n * {"G": 1024, "M": 1, "K": 1 / 1024}[s.rstrip("B").rstrip("i")[-1]]


def import_baseline(summary_path):
    s = json.loads(Path(summary_path).read_text(encoding="utf-8"))
    stages = s["performance"]["stages"]
    mem = [[x["t"], round(_mib(x["mem"]), 1)] for x in s["cpu_samples"]]
    return {
        "exp_id": "A0", "module": "pipeline", "variant": "fp32", "run": 1, "input": "pilot-5min",
        "cpu_limit": s["cpu_limit"], "env": "local-amd64",
        "env_fingerprint": {"git_head": "unknown", "branch": "unknown", "image_id": "unknown", "lib_versions": {},
                            "thread_env": {}, "host_load_1m": None, "timestamp": "unknown", "measure_lock_held": False},
        "metrics": {
            "elapsed_s": s["performance"]["elapsed_ms"] / 1000,
            "stage_s": {k: v["elapsed_ms"] / 1000 for k, v in stages.items()},
            "cgroup_peak_mib": max(m[1] for m in mem),
            "mem_series": mem,
            "cpu_series": [[x["t"], x["cpu_percent"]] for x in s["cpu_samples"]],
        },
        "notes": "기준선 261124-02-pilot-5min/summary.json 변환본(재측정 아님). 지문 값은 당시 기록이 없어 unknown/null. "
                 "elapsed_s=fusion.run 범위(worker 전체는 356.675s). 시계열 t 는 업로드 시작 기준.",
    }


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--import-baseline"]:
        Path(a[2]).write_text(json.dumps(import_baseline(a[1]), indent=2, ensure_ascii=False), encoding="utf-8")
        a = [a[2]]
    bad = 0
    for f in a:
        errs = validate(json.loads(Path(f).read_text(encoding="utf-8")))
        print(("FAIL " if errs else "PASS ") + f)
        for e in errs:
            print("  -", e)
        bad += bool(errs)
    sys.exit(1 if bad or not a else 0)
