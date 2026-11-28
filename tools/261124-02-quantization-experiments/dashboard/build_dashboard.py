#!/usr/bin/env python3
"""양자화 실험 정적 대시보드 생성기. 결과 JSON 디렉터리를 읽어 단일 HTML을 만든다(외부 네트워크 없음).

  python3 dashboard/build_dashboard.py            # docs/reports/261124-11-quantization-experiments/dashboard.html
  python3 dashboard/build_dashboard.py --fixtures # fixtures/ 합성 결과 -> dashboard/dashboard-fixture.html (본 산출물 아님)
"""
import argparse, glob, html, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
REP = ROOT / "docs/reports/261124-11-quantization-experiments"
BASE = ROOT / "docs/reports/261124-02-pilot-5min"
OLD = ROOT / "docs/reports/261118-01-fusion-experiment-dashboard.html"  # CSS 출처(tools/261124-01 빌더와 동일)

STAGE_NAME = {"scene_split": "장면 분할", "audio_extract": "오디오 추출", "video_score": "영상 점수화",
              "speech_transcription": "음성 인식", "audio_events": "음향 이벤트", "event_assembly": "이벤트 조립"}
STAGE_COLOR = {"scene_split": "#3268d5", "audio_extract": "#138a83", "video_score": "#d18a27",
               "speech_transcription": "#7a5fc4", "audio_events": "#cc5962", "event_assembly": "#8290a7"}
VCOL = ["#3268d5", "#d18a27", "#138a83", "#cc5962", "#7a5fc4", "#8290a7"]
# 허용 기준은 config.json 의 acceptance_proposed 단일 출처. 키가 없으면 "기준 없음".
# 기준 키 -> 정확도 JSON 실제 키 (flip_at_0.5 는 JSON 에서 건수이고 비율은 flip_rate, 장면 분할 임베딩은 cos_mean)
ALIAS = {"flip_at_0.5": "flip_rate", "embed_cosine_mean": "cos_mean"}
MOD_ACC = [("video_score", "R(2+1)D 영상 점수화"), ("scene_split", "CLIP 장면 분할"), ("audio_events", "YAMNet 음향 이벤트")]


def load_accept():
    try:
        c = json.load(open(EXP / "config.json", encoding="utf-8")).get("acceptance_proposed") or {}
    except Exception:
        c = {}
    return c


ACCEPT = load_accept()


def criteria(mod):
    """모듈의 판정 기준 [(config키, op, 임계값)]. 비교 가능한 [op, 값] 항목만."""
    out = []
    for k, v in (ACCEPT.get(mod) or {}).items():
        if isinstance(v, list) and len(v) == 2: out.append((k, v[0], v[1]))
    return out


def judge(op, th, x):
    return {">=": x >= th, "<=": x <= th, "==": x == th}[op]


def esc(x): return html.escape(str(x))
def mem_mib(s):
    m = re.match(r"([\d.]+)\s*(GiB|MiB|KiB)", s)
    return float(m.group(1)) * {"GiB": 1024, "MiB": 1, "KiB": 1 / 1024}[m.group(2)]
def hms(sec):
    sec = int(round(sec))
    return f"{sec // 3600}시간 {sec % 3600 // 60}분" if sec >= 3600 else f"{sec // 60}분 {sec % 60}초"


def line_svg(pts, xmax, ymax, color, h=150, w=1000):
    if not pts or xmax <= 0: return ""
    p = " ".join(f"{x / xmax * w:.1f},{h - min(y, ymax) / ymax * (h - 4) - 2:.1f}" for x, y in pts)
    return f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="1.6" vector-effect="non-scaling-stroke"/>'


def load_json(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception as e:
        print(f"skip {p}: {e}", file=sys.stderr)


def baseline():
    """기준선 summary/result.json을 스키마 모양의 결과 1개로 변환. 없으면 None."""
    S, R = load_json(BASE / "summary.json"), load_json(BASE / "result.json")
    if not (S and R): return None
    st = R["performance"]["stages"]
    cpu = [(c["t"], float(c["cpu_percent"]), mem_mib(c["mem"])) for c in S["cpu_samples"]]
    return {"exp_id": "baseline", "module": "pipeline", "variant": "fp32", "run": 0, "input": "pilot-5min",
            "cpu_limit": S["cpu_limit"], "env": "local-amd64", "cache": None, "_baseline": True,
            "env_fingerprint": {"git_head": "-", "branch": "-", "host_load_1m": None, "timestamp": "2026-11-24"},
            "metrics": {"elapsed_s": R["performance"]["elapsed_ms"] / 1000,
                        "stage_s": {k: v["elapsed_ms"] / 1000 for k, v in st.items()},
                        "rss_peak_mib": max(c[2] for c in cpu),
                        "mem_series": [[c[0], c[2]] for c in cpu], "cpu_series": [[c[0], c[1]] for c in cpu]},
            "notes": "기준선 261124-02-pilot-5min (Docker amd64 FP32, 1회). docker stats 표본 최대 메모리."}


def load_results(rdir):
    # baseline-import 는 기준선 폴더(BASE)에서 직접 만든 baseline 과 중복이라 제외
    res = [r for f in sorted(glob.glob(str(rdir / "results/*.json"))) if "baseline-import" not in f and (r := load_json(f)) and "metrics" in r]
    for f in sorted(glob.glob(str(rdir / "accuracy/*/*.json"))):  # 정확도 JSON: 스키마형이면 결과로, 평면 dict면 accuracy로
        a = load_json(f)
        if not isinstance(a, dict) or not ("exp_id" in a or "metrics" in a): continue  # 보조 JSON(fp32-repro 등) 제외
        if "metrics" in a: res.append(a)
        else:
            acc = a.get("accuracy", a)
            res.append({"exp_id": a.get("exp_id", Path(f).stem), "module": a.get("module", Path(f).parent.name),
                        "variant": a.get("variant", Path(f).stem), "run": a.get("run", 1), "input": a.get("input", "other"),
                        "env": a.get("env"), "metrics": {}, "accuracy": {k: v for k, v in acc.items() if isinstance(v, (int, float))}})
    return res


def status_rows():
    try:
        rows = []
        for l in (EXP / "status.md").read_text(encoding="utf-8").splitlines():
            c = [x.strip() for x in l.strip().strip("|").split("|")]
            if l.startswith("|") and len(c) >= 5 and re.match(r"^[A-Z]\d", c[0]):
                rows.append((c[0], c[1], c[4]))
        return rows
    except Exception:
        return []


def sec(title, sub, body):
    return f'<div class="section-title"><h2>{title}</h2><p>{sub}</p></div><article class="card panel">{body}</article>'


def empty(msg): return f'<p class="desc">{msg}</p>'


def has_result(sid, res, kind):
    """status ID(B1.1, 'B1.2–4' 범위 포함)에 해당하는 결과 수. kind: time|acc"""
    m = re.match(r"^([A-Z]\d+\.?)(\d+)?(?:[–-](\d+))?", sid)
    if not m: return 0
    base, lo, hi = m.group(1), m.group(2), m.group(3)
    n = 0
    for r in res:
        if r.get("_baseline"): continue
        e = r["exp_id"]
        ok = (e == sid) if not hi else (e.startswith(base) and e[len(base):].isdigit() and int(lo) <= int(e[len(base):]) <= int(hi))
        if not hi and not lo: ok = e == base or e.startswith(base + ".")
        if ok and ((kind == "acc") == bool(r.get("accuracy"))): n += 1
    return n


def s_status(rows, res=()):
    if not rows: return ""
    col = {"done": "#138a83", "doing": "#3268d5", "blocked": "#cc5962", "needs-user": "#d18a27", "todo": "#8290a7"}
    t = ""
    for i, n, st in rows:
        key = re.match(r"^(\w+)", st).group(1) if st else ""
        nt, na = has_result(i, res, "time"), has_result(i, res, "acc")
        got = " · ".join(x for x in (f"시간 {nt}건" if nt else "", f"정확도 {na}건" if na else "") if x) or "미측정"
        t += f'<tr><td><b>{esc(i)}</b></td><td>{esc(n)}</td><td><span class="tag" style="color:{col.get(key, "#555")}">{esc(st[:40])}</span></td><td>{esc(got)}</td></tr>'
    return sec("1. 진행표", "status.md 파싱 + 결과 JSON 매칭(exp_id)", f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>ID</th><th>작업</th><th>상태</th><th>결과</th></tr></thead><tbody>{t}</tbody></table></div>')


def latest(res):
    d = {}
    for r in res:
        k = (r["module"], r["variant"], r["input"])
        if k not in d or r["run"] >= d[k]["run"]: d[k] = r
    return d


def med(v):
    v = sorted(v); n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def s_compare(res):
    """exp_id/모듈/변종/입력별로 run 을 묶어 중앙값·범위·단계 막대·기준선 대비 배율을 낸다."""
    timed = [r for r in res if r["metrics"].get("elapsed_s") is not None or r["metrics"].get("stage_s")]
    G = {}
    for r in timed: G.setdefault((r["exp_id"], r["module"], r["variant"], r["input"]), []).append(r)
    base = next((r for r in res if r.get("_baseline")), None)
    if not G: return sec("2. 실행 묶음(중앙값·범위)", "", empty("시간 결과 없음 (미측정)"))
    body = ""
    for (eid, mod, var, inp), rs in sorted(G.items(), key=lambda kv: (kv[0][0] == "baseline", kv[0])):
        rs = sorted(rs, key=lambda r: r["run"])
        ref = base if (base and mod == "pipeline" and inp == base["input"] and eid != "baseline") else None
        stages = [k for k in STAGE_NAME if any(k in r["metrics"].get("stage_s", {}) for r in rs)]
        el = [r["metrics"]["elapsed_s"] for r in rs if "elapsed_s" in r["metrics"]]
        peak = [r["metrics"].get("cgroup_peak_mib") or r["metrics"].get("rss_peak_mib") for r in rs]; peak = [p for p in peak if p]
        loads = [(r.get("env_fingerprint") or {}).get("host_load_1m") for r in rs]
        badges = (f'<span class="tag">n={len(rs)}</span> <span class="tag">env {esc(rs[0].get("env"))}</span>'
                  + (' <span class="tag" style="color:#cc5962"><b>에뮬레이션 · 속도 결론 불가</b></span>' if rs[0].get("env") == "local-amd64" else "")
                  + (f' <span class="tag">시작 load {", ".join("-" if x is None else f"{x:.2f}" for x in loads)}</span>' if any(x is not None for x in loads) else ""))
        head = f'<h3>{esc(eid)} · {esc(mod)}/{esc(var)} · {esc(inp)}</h3><p class="desc">{badges}</p>'
        if not stages and not el:
            body += head + empty("시간 단계 없음"); continue
        rows = ""; mx = 1e-9
        for k in stages:
            v = [r["metrics"]["stage_s"][k] for r in rs if k in r["metrics"].get("stage_s", {})]
            mx = max(mx, med(v))
        for k in stages:
            v = [r["metrics"]["stage_s"][k] for r in rs if k in r["metrics"].get("stage_s", {})]
            m = med(v); b = (ref["metrics"].get("stage_s") or {}).get(k) if ref else None
            ratio = "—"
            if b: ratio = f"×{m / b:.2f} <small>(×{min(v) / b:.2f}~×{max(v) / b:.2f})</small>"
            hl = ' style="background:#fff9ee"' if k == "scene_split" and b else ""
            runs = " / ".join(f"{x:.1f}" for x in v)
            rows += (f'<tr{hl}><td><i style="display:inline-block;width:9px;height:9px;border-radius:2px;background:{STAGE_COLOR[k]}"></i> {STAGE_NAME[k]}</td>'
                     f'<td>{"—" if not b else f"{b:.1f}"}</td><td>{runs}</td><td><b>{m:.1f}</b></td><td>{min(v):.1f} ~ {max(v):.1f} <small>(편차 {max(v) - min(v):.1f}초)</small></td><td>{ratio}</td>'
                     f'<td style="min-width:120px"><div class="track"><div class="fill" style="width:{m / mx * 100:.1f}%;background:{STAGE_COLOR[k]}"></div></div></td></tr>')
        if el:
            b = ref["metrics"].get("elapsed_s") if ref else None
            rows += (f'<tr><td><b>총 소요</b></td><td>{"—" if not b else f"{b:.1f}"}</td><td>{" / ".join(f"{x:.1f}" for x in el)}</td><td><b>{med(el):.1f}</b></td>'
                     f'<td>{min(el):.1f} ~ {max(el):.1f}</td><td>{"—" if not b else f"×{med(el) / b:.2f} <small>(×{min(el) / b:.2f}~×{max(el) / b:.2f})</small>"}</td><td></td></tr>')
        if peak:
            b = (ref["metrics"].get("cgroup_peak_mib") or ref["metrics"].get("rss_peak_mib")) if ref else None
            rows += (f'<tr><td><b>peak 메모리(MiB)</b></td><td>{"—" if not b else f"{b:.0f}"}</td><td>{" / ".join(f"{x:.0f}" for x in peak)}</td><td><b>{med(peak):.0f}</b></td>'
                     f'<td>{min(peak):.0f} ~ {max(peak):.0f}</td><td>{"—" if not b else f"×{med(peak) / b:.2f}"}</td><td></td></tr>')
        note = '<div class="notice">기준선 = 261124-02-pilot-5min 1회(배율 분모). 해당 과거 행에는 Git/image/library/host 지문이 없어 A0c와의 배율은 숫자 대조일 뿐 원인·성능 차이의 통제 비교가 아닙니다. 반복 간 범위도 함께 본다.</div>' if ref else ""
        body += (head + '<div class="table-wrap"><table class="mini-table"><thead><tr><th>단계</th><th>기준선(초)</th><th>run별(초)</th><th>중앙값</th><th>범위</th><th>기준선 대비 배율(범위)</th><th>중앙값 막대</th></tr></thead>'
                 f'<tbody>{rows}</tbody></table></div>{note}')
    return sec("2. 실행 묶음(중앙값·범위·기준선 대비)", "exp_id·모듈·변종·입력으로 자동 그룹핑, 새 결과 JSON이 생기면 재생성만으로 포함", body)


def s_series(res):
    groups = {}
    for r in res:
        if r["metrics"].get("mem_series") or r["metrics"].get("cpu_series"):
            groups.setdefault((r["module"], r["input"]), {})[r["variant"]] = r  # run 오름차순 정렬 가정 아님 -> 아래서 최신 선택
    L = latest([r for r in res if r["metrics"].get("mem_series") or r["metrics"].get("cpu_series")])
    body = ""
    for (mod, inp) in sorted({(k[0], k[2]) for k in L}):
        vs = sorted([(k[1], r) for k, r in L.items() if k[0] == mod and k[2] == inp], key=lambda x: (x[0] != "fp32", x[0]))
        for key, label, unit in (("mem_series", "메모리", "MiB"), ("cpu_series", "CPU", "%")):
            ser = [(v, r["metrics"][key], r) for v, r in vs if r["metrics"].get(key)]
            if not ser: continue
            xmax = max(p[0] for _, s, _ in ser for p in s) or 1
            ymax = max(p[1] for _, s, _ in ser for p in s) * 1.1 or 1
            lim = ""
            if key == "cpu_series":
                cl = ser[0][2].get("cpu_limit")
                if cl:
                    ymax = max(ymax, cl * 110)
                    y = 150 - cl * 100 / ymax * 146 - 2
                    lim = f'<line x1="0" x2="1000" y1="{y:.1f}" y2="{y:.1f}" stroke="#cc5962" stroke-dasharray="5 4" vector-effect="non-scaling-stroke"/>'
            lines = "".join(line_svg(s, xmax, ymax, VCOL[i % len(VCOL)]) for i, (_, s, _) in enumerate(ser))
            leg = "".join(f'<span><i style="background:{VCOL[i % len(VCOL)]}"></i>{esc(v)}</span>' for i, (v, _, _) in enumerate(ser))
            extra = f" · 점선 = CPU 한도 {ser[0][2]['cpu_limit'] * 100:.0f}%" if lim else ""
            body += (f'<h3>{esc(mod)} · {esc(inp)} · {label}</h3><svg class="chart" viewBox="0 0 1000 150" preserveAspectRatio="none" role="img" aria-label="{label} 시계열">{lines}{lim}</svg>'
                     f'<div class="legend">{leg}<span>x: 0~{xmax:.0f}초, y: 0~{ymax:.0f} {unit}{extra}</span></div>')
    return sec("3. 동시 메모리·CPU 시계열 겹침", "FP32 대 변종, 같은 축", body or empty("시계열 없음"))


def s_overhead(res):
    a2 = [r for r in res if r["exp_id"].startswith("A2") and r["metrics"].get("stage_s") and r["metrics"].get("elapsed_s")]
    if not a2: return sec("4. 전달 오버헤드 비율", "A2 결과가 있을 때", empty("A2 결과 없음"))
    body = ""
    for r in a2:
        el = r["metrics"]["elapsed_s"]
        body += f'<h3>{esc(r["exp_id"])} · {esc(r["variant"])} · run {r["run"]} <small>(총 {el:.1f}초)</small></h3>'
        for k, v in r["metrics"]["stage_s"].items():
            body += f'<div class="bar-row"><span class="bar-label">{esc(STAGE_NAME.get(k, k))}</span><div class="track"><div class="fill" style="width:{min(v / el, 1) * 100:.1f}%;background:{STAGE_COLOR.get(k, "#8290a7")}"></div></div><span class="bar-value">{v / el * 100:.1f}%</span></div>'
    return sec("4. 전달 오버헤드 비율", "단계 시간 / 총 시간", body)


def s_accuracy(res):
    acc = [r for r in res if r.get("accuracy")]
    done = ACCEPT.get("confirmed")
    badge = '<span class="tag" style="color:#138a83">확정</span>' if done else '<span class="tag" style="color:#d18a27"><b>미확정(작업 채택)</b></span>'
    why = ACCEPT.get("adopted_as_working_assumption", "")
    body = f'<p class="desc">허용 기준 {badge} · 출처 config.json acceptance_proposed. {esc(why)}</p>'
    if not ACCEPT: body += '<div class="notice">config.json 에 acceptance_proposed 없음 — 모든 판정은 "기준 없음".</div>'
    for mod, title in MOD_ACC:
        rs = sorted((r for r in acc if r["module"] == mod), key=lambda r: (r["input"], r["variant"], r["run"]))
        cr = criteria(mod)
        body += f'<h3>{esc(title)} <small>({mod})</small></h3>'
        if not rs: body += empty("정확도 결과 없음 (미측정)"); continue
        metric_labels = {"subclip_pearson": "score_pearson", "subclip_mae": "score_mae"}
        th = "".join(f'<th>{esc(metric_labels.get(k, k))}<br><small>{esc(ALIAS.get(k, k))} {op} {v}</small></th>' for k, op, v in cr)
        trs = ""
        for r in rs:
            a = r["accuracy"]; cells = ""; verdicts = []
            for k, op, v in cr:
                x = a.get(ALIAS.get(k, k), a.get(k))
                if x is None: cells += "<td>—</td>"; verdicts.append(None); continue
                ok = judge(op, v, x); verdicts.append(ok)
                cells += f'<td>{x:.4g} <span class="tag" style="color:{"#138a83" if ok else "#cc5962"}">{"통과" if ok else "미달"}</span></td>'
            ref = "fp32" in r["variant"] and "int8" not in r["variant"]
            if not cr: ver = "기준 없음"
            elif ref: ver = "참조(FP32)"
            elif any(x is False for x in verdicts): ver = '<b style="color:#cc5962">미달</b>'
            elif any(x is None for x in verdicts): ver = "미결"
            else: ver = '<b style="color:#138a83">통과</b>'
            extra = ""
            if mod == "scene_split" and "cut_f1_tol0.2" in a: extra = f' <small>F1(±0.2s) {a["cut_f1_tol0.2"]:.2f}</small>'
            if mod == "audio_events" and "gate_positive_ref" in a: extra = f' <small>양성 {a["gate_positive_ref"]}개</small>'
            trs += f'<tr><td>{esc(r["variant"])}{extra}</td><td>{esc(r["input"])}</td><td>{esc(r["exp_id"])} r{r["run"]}</td>{cells}<td>{ver}</td></tr>'
        body += f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>변종</th><th>입력</th><th>실험</th>{th}<th>판정</th></tr></thead><tbody>{trs}</tbody></table></div>'
    rwf_path = ROOT / "docs/reports/261129-01-experiment-provenance/rwf2000-official-val-rerun.json"
    rwf = load_json(rwf_path) if rwf_path.exists() else None
    if rwf and rwf.get("complete"):
        body += '<h3>RWF-2000 공식 validation 재현 <small>(400 clips, 200/class, threshold 0.5)</small></h3>'
        rows = ""
        for name, metric in rwf["metrics"].items():
            model = rwf["models"][name]
            flips = metric.get("vs_onnx_fp32", {}).get("flip_at_0.5")
            flip_text = "—" if flips is None else f'{flips}/400 ({metric["vs_onnx_fp32"]["flip_rate"]:.2%})'
            rows += (f'<tr><td>{esc(name)}</td><td>{metric["accuracy"]:.2%}</td><td>{metric["macro_f1"]:.4f}</td>'
                     f'<td>{flip_text}</td><td>{metric["mean_inference_seconds_per_video"]:.3f}</td>'
                     f'<td>{model["bytes"] / 2**20:.1f}</td></tr>')
        body += ('<div class="table-wrap"><table class="mini-table"><thead><tr><th>모델</th><th>Accuracy</th><th>Macro F1</th>'
                 '<th>FP32 ONNX 대비 flip@0.5</th><th>추론 초/clip</th><th>파일 MiB</th></tr></thead><tbody>'
                 f'{rows}</tbody></table></div><div class="notice">이전 RWF 결과와 400개 순서·세 ONNX SHA·혼동행렬이 일치했습니다. 초/clip은 한 번의 ARM64 고정-threshold 평가에서 얻은 추론 구간으로 속도 gate 결론이 아닙니다. '
                 f'<a href="../261129-01-experiment-provenance/rwf2000-official-val-rerun.json">전체 결과 JSON</a>.</div>')
    body += '<div class="notice">정확도 JSON은 시간 지표가 없다(속도 결론에 사용 금지). R(2+1)D 뒤집힘은 JSON의 flip_rate(비율)로 판정하며 flip_at_0.5는 건수다. 측정 단위는 input별로 다르다: pilot-5min은 dense subclip, RWF-2000은 labeled clips. 시험 표본·FP32 기준 흔들림은 status.md 참고.</div>'
    if any(r.get("input") == "rwf2000-official-val" for r in acc):
        body += '<div class="notice">RWF-2000 official val 행은 독립 라벨 400개 단위의 clip-level 비교다. threshold=0.5 고정, 해당 split threshold tuning 없음; subclip 평가와 구분해서 본다.</div>'
    return sec("5. 정확도 Δ · 후보별 판정", "FP32 기준선 대비, 기준값 병기", body)


def s_env(res):
    t = ""
    for r in sorted(res, key=lambda r: (r["exp_id"], r["module"], r["variant"], r["input"], r["run"])):
        local = r.get("env") == "local-amd64"
        ld = (r.get("env_fingerprint") or {}).get("host_load_1m")
        ldc = "—" if ld is None else f'<span style="color:{"#cc5962" if ld >= 6 else "inherit"}">{ld:.2f}</span>'
        timed = r["metrics"].get("elapsed_s") is not None
        verdict = "<b style=color:#cc5962>속도 결론 불가</b>" if (local or not timed) else ""
        t += (f'<tr><td>{esc(r["exp_id"])}</td><td>{esc(r["module"])}/{esc(r["variant"])}</td><td>{esc(r["input"])}</td><td>{r["run"]}</td><td>{esc(r.get("cache") or "—")}</td>'
              f'<td><span class="tag">{esc(r.get("env"))}</span>{" 에뮬레이션" if local else ""} {verdict}</td><td>{ldc}</td><td>{esc(r.get("cpu_limit", "—"))}</td></tr>')
    return sec("6. 환경·실행 배지", "시작 load(1분) 6 이상은 붉게. local-amd64는 Apple 호스트 위 에뮬레이션이라 속도 결론 불가, 정확도 전용 행은 시간 지표 없음",
               f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>실험</th><th>모듈/변종</th><th>입력</th><th>run</th><th>cache</th><th>env</th><th>시작 load</th><th>CPU 한도</th></tr></thead><tbody>{t}</tbody></table></div>')


def s_reading_guide(res):
    b1 = lambda v: next((r for r in res if r.get("exp_id") == "B1.2" and r.get("variant") == v), None)
    ort32, ort8, torch = b1("local-ort-fp32"), b1("local-ort-int8-static-pc"), b1("local-torch-fp32")
    runtime = "단독 runtime 자료 없음"
    if ort32 and ort8 and torch:
        a, q, t = (x["metrics"] for x in (ort32, ort8, torch))
        stage_s, rss = a["stage_s"]["video_score"], a["rss_peak_mib"]
        qsec, qrss = q["stage_s"]["video_score"], q["rss_peak_mib"]
        runtime = (f'관측 최고 단독 runtime은 static QDQ: {qsec:.2f}s / {qrss:.0f} MiB. '
                   f'ORT FP32 {stage_s:.2f}s / {rss:.0f} MiB 대비 {100*(1-qsec/stage_s):.1f}% 짧고 {100*(1-qrss/rss):.1f}% 낮습니다. '
                   f'Torch FP32 대비는 {100*(1-qsec/t["stage_s"]["video_score"]):.1f}% / {100*(1-qrss/t["rss_peak_mib"]):.1f}% 개선입니다.')
    image = ('<figure class="architecture-figure"><img src="261129-02-quantization-system-flow.svg" '
             'alt="기존 Fusion의 CLIP·R(2+1)D·YAMNet·Whisper 흐름과 양자화 후보 경로, 폭력 판정 gate 및 실행 환경 비교">'
             '<figcaption>현재 제품 흐름과 실험용 backend 후보. <a href="261129-02-quantization-system-flow.mmd">Mermaid 원문</a></figcaption></figure>')
    body = f'''<div class="guide-grid">
<div><b>1 · 점수 보존</b><p>Pearson은 FP32 점수와 선형 일치, MAE는 평균 절대 차, flip은 고정 판정 threshold를 넘나든 입력 비율입니다. 허용치는 제안값입니다.</p></div>
<div><b>2 · 폭력 라벨</b><p>Accuracy는 전체 정답률, balanced accuracy는 두 클래스 recall의 평균, violent recall은 실제 폭력을 놓치지 않은 비율, F1은 precision·recall 균형, AUROC는 threshold 전반의 분리력을 봅니다.</p></div>
<div><b>3 · 자원 성능</b><p>초는 입력 처리 시간, RSS/peak MiB는 실행 중 메모리, 파일 MiB는 저장 크기입니다. 파일 축소만으로 속도나 실행 메모리가 줄었다고 볼 수 없습니다.</p></div>
</div>
<div class="notice"><b>관측 최고 단독 runtime:</b> {esc(runtime)}<br>이 비교는 ARM64 단 1회이고 시작 load 7.70–8.73으로 유효 성능 승자나 제품 승인으로 볼 수 없습니다. 전체 Fusion 재측정의 바깥 wall 시간은 414.38s 중앙값(3회, Docker amd64 에뮬레이션)이고, 아래 반복표는 계측 범위가 다른 elapsed_s를 사용합니다. 둘은 직접 비교하지 않습니다. 과거 351.3s 기준선은 환경 지문이 없어 직접 성능 비교가 불가하며, Linux x86 반복 runtime 승자는 아직 없습니다.</div>
<div class="notice"><b>정확도별 최선도 다릅니다.</b> RWF-2000 400개에서는 static QDQ가 FP32와 Accuracy 85.75%·Macro F1 0.8555를 유지하고 0/400 flip으로 점수 보존이 가장 좋았습니다. AIRTLab+VID 697개에서는 dynamic INT8이 Accuracy 75.61%·violent recall 72.06%로 가장 높았지만 FP32 flip 1.43%가 제안 1% 기준을 넘었습니다. 최선 후보와 지표 정의·브랜치 인수인계는 <a href="../../handoff/261129-02-quantization-branch-summary.md">브랜치 요약</a>을 참고하세요.</div>
{image}'''
    return sec("읽는 방법 · 지금 말할 수 있는 결론", "품질 비교, 실행 성능, 제품 도입은 서로 다른 검증 단계", body)


def s_experiment_story(res):
    a0 = [r for r in res if r.get("exp_id") == "A0" and r.get("module") == "pipeline" and r.get("metrics", {}).get("elapsed_s")]
    a0b = [r for r in res if r.get("exp_id") == "A0b" and r.get("module") == "pipeline" and r.get("metrics", {}).get("elapsed_s")]
    a0_m = med([r["metrics"]["elapsed_s"] for r in a0]) if a0 else None
    a0b_m = med([r["metrics"]["elapsed_s"] for r in a0b]) if a0b else None
    base = next((r["metrics"]["elapsed_s"] for r in res if r.get("_baseline")), None)
    a0_txt = f'{a0_m:.1f}초 / {len(a0)}회' if a0_m is not None else "기록 없음"
    a0b_txt = f'{a0b_m:.1f}초 / {len(a0b)}회' if a0b_m is not None else "기록 없음"
    base_txt = f'{base:.1f}초' if base is not None else "기록 없음"
    change = f'{(a0b_m / base - 1) * 100:+.1f}%' if a0b_m is not None and base else "—"
    rows = [
        ("0 · 계획과 기준선", "같은 5분 영상에서 한 번에 변수를 하나씩 바꾸고 3회 중앙값을 보도록 계획. 먼저 기존 FP32 기준선과 환경을 확인했습니다.", f"기준선 {base_txt}", "속도·메모리 판정 기준점"),
        ("1 · A0: FP32 반복", "양자화 전 반복 편차부터 확인. 기준선보다 느린 run이 나온 이유를 로그에서 추적했습니다.", f"{a0_txt}", "HF Hub 오프라인 재시도 약 69초가 섞임"),
        ("2 · 원인 수정 후 A0b", "네트워크가 막힌 컨테이너에서 모델 캐시를 조회하며 기다리지 않도록 HF_HUB_OFFLINE / TRANSFORMERS_OFFLINE을 설정했습니다.", f"{a0b_txt} · 기준선 대비 {change}", "scene_split 잔차는 기준선보다 여전히 김"),
        ("3 · A1/A2: 병목 분리", "모듈 단독 실행과 디코딩·입출력을 나눠 양자화 전에 비용이 큰 위치를 찾았습니다.", "CLIP scene_split · R(2+1)D video_score · Whisper · YAMNet", "video_score 디코딩+전처리가 약 60%"),
        ("4 · A3/A4/A5: 대조군", "모델 간 동시 실행, 메모리 상한 조건, YAMNet 스레드 수만 바꾸는 FP32 대조를 측정했습니다.", "A3 3회 · A4 3회 · A5 유효 12회 (t1 r02 제외)", "양자화가 아닌 병목·환경 진단"),
        ("5 · B1/B2/B3: 모델 후보", "같은 입력의 FP32 출력과 변환본 출력을 대조한 뒤 제안 허용 기준을 적용했습니다. 정확도 gate 실패 모델은 시간 측정으로 넘기지 않았습니다.", "R(2+1)D 정적 QDQ · CLIP 동적 · YAMNet 동적", "양자화 변환본 속도·RSS는 미측정"),
        ("6 · A7/B1.2/B2.0 로컬 후속", "A2에서 찾은 seek 병목의 대안과 R(2+1)D 단독 runtime, CLIP FP32 재현을 로컬에서 확인했습니다.", "A7 점수 동일·decoder 50.2% 감소; B1.2 각 1회; B2.0 14 cuts × 3회", "ARM64 탐색값이며 Linux x86 gate 아님"),
        ("7 · 다음 판정", "정확도 기준을 먼저 확정하고, 통과 후보만 FP32/ONNX FP32/양자화본을 같은 Linux x86 환경에서 3회 비교합니다.", "runtime → 단일 모델 통합 → 누적 조합 → 장시간 E2E", "제품 경로는 아직 기존 runtime"),
    ]
    trs = "".join(f'<tr><td><b>{esc(a)}</b></td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td></tr>' for a,b,c,d in rows)
    body = f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>순서</th><th>무엇을 했나 · 이유</th><th>현재 기록</th><th>해석·실패 원인</th></tr></thead><tbody>{trs}</tbody></table></div>'
    body += '<div class="notice">A0/A0b는 오프라인 동작을 고치기 전·후 비교입니다. 기준선 당시의 host 상태 기록이 없어 절대 성능으로 일반화하지 않습니다. A5 t1 r02는 시작 load 8.41로 load gate를 넘어서 유효 반복에서 제외했습니다. local-amd64 시간은 Linux x86 서버 성능 결론이 아닙니다.</div>'
    return sec("실험은 왜 이 순서였나", "기준선 신뢰도 → 병목 격리 → 정확도 gate → 속도·메모리 → 통합", body)


def s_speed_evidence(res):
    def group(eid, module=None, variant=None):
        return [r for r in res if r.get("exp_id") == eid and (module is None or r.get("module") == module)
                and (variant is None or r.get("variant") == variant) and r.get("metrics", {}).get("elapsed_s") is not None]
    def medv(rs, key):
        vals = [r["metrics"].get(key) for r in rs if isinstance(r["metrics"].get(key), (int,float))]
        return med(vals) if vals else None
    def show(x, unit="초"):
        return "미측정" if x is None else f"{x:,.1f} {unit}"
    base = next((r for r in res if r.get("_baseline")), None)
    a0, a0b = group("A0", "pipeline", "fp32"), group("A0b", "pipeline", "fp32")
    cases = [
        ("전체 Fusion FP32", "기준선 1회", show(base["metrics"].get("elapsed_s") if base else None), show(base["metrics"].get("cgroup_peak_mib") if base else None, "MiB"), "기준선 환경 지문·host load 일부 없음"),
        ("전체 Fusion FP32", f"A0 {len(a0)}회 (Hub 재시도 포함)", show(medv(a0,"elapsed_s")), show(medv(a0,"cgroup_peak_mib"),"MiB"), "첫 재현군; 양자화 실행 아님"),
        ("전체 Fusion FP32", f"A0b {len(a0b)}회 (오프라인 env)", show(medv(a0b,"elapsed_s")), show(medv(a0b,"cgroup_peak_mib"),"MiB"), "수정 후 중앙값; 기준선 대비 참고값"),
    ]
    a1spec = [("scene_split","fp32-scene_split","CLIP+HSV 단독"),("video_score","fp32-video_score","R(2+1)D 단독"),
              ("speech_transcription","fp32-speech_transcription","Whisper 단독"),("audio_events","fp32-audio_events","YAMNet 단독")]
    for mod,var,label in a1spec:
        rs=group("A1",mod,var)
        stages=[r.get("metrics",{}).get("stage_s",{}).get(mod) for r in rs]
        stages=[x for x in stages if isinstance(x,(int,float))]
        rss=[r["metrics"].get("rss_peak_mib") for r in rs if r["metrics"].get("rss_peak_mib")]
        cases.append((label,f"A1 {len(rs)}회",show(med(stages) if stages else None),show(med(rss) if rss else None,"MiB"),"FP32 병목 기준; int8 대조 없음"))
    for variant,label in (("local-torch-fp32","R(2+1)D Torch FP32 ARM64 탐색"),("local-ort-fp32","R(2+1)D ONNX FP32 ARM64 탐색"),("local-ort-int8-static-pc","R(2+1)D static QDQ ARM64 탐색")):
        rs=group("B1.2","video_score",variant)
        if rs:
            r=rs[0]; m=r["metrics"]
            cases.append((label,"B1.2 local-arm64 n=1",show(m.get("stage_s",{}).get("video_score")),show(m.get("rss_peak_mib"),"MiB"),"단일 run; Linux x86 도입 gate 아님"))
    trs="".join(f'<tr><td>{esc(a)}</td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td>{esc(e)}</td></tr>' for a,b,c,d,e in cases)
    body=f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>비교 대상</th><th>조건</th><th>시간 중앙값</th><th>메모리 값</th><th>비교 가능 범위</th></tr></thead><tbody>{trs}</tbody></table></div>'
    body += '<div class="notice"><b>직접 양자화 성능 비교:</b> R(2+1)D ARM64 파일럿은 각 1회뿐이며 실행 load도 시작값이 아닌 사후 표본입니다. 도입 gate와 실제 Linux x86 결론에 쓸 수 없습니다. CLIP/YAMNet 변환본 runtime은 미측정입니다.</div>'
    return sec("기존과 대비할 수 있는 성능 실험", "FP32 진단과 R(2+1)D 단일 ARM64 파일럿; 제품용 반복 비교는 미완료", body)


def _variant(res, module, variant, input_name=None):
    return next((r for r in res if r.get("module")==module and r.get("variant")==variant
                 and (input_name is None or r.get("input")==input_name) and r.get("accuracy")), None)


def s_candidate_shortlist(res):
    specs = [
        ("R(2+1)D-18 · 정적 QDQ int8 / per-channel", "video_score", "onnx-fp32", "onnx-int8-static-qdq-pc", "pilot-5min"),
        ("CLIP ViT-B/32 · dynamic int8 / per-channel + skip-tail", "scene_split", "fp32", "dyn-int8-pc-skip-tail", "pilot-5min"),
        ("YAMNet · dynamic int8", "audio_events", "onnx-fp32", "onnx-int8-dynamic", "pilot-5min"),
    ]
    rows=[]
    for title,mod,basevar,qvar,inp in specs:
        ref=_variant(res,mod,basevar,inp); cand=_variant(res,mod,qvar,inp)
        bsize=(ref or {}).get("metrics",{}).get("model_file_mib")
        qsize=(cand or {}).get("metrics",{}).get("model_file_mib")
        shrink=f"{(1-qsize/bsize)*100:.1f}%" if bsize and qsize else "—"
        a=(cand or {}).get("accuracy",{})
        if mod=="video_score":
            metric=f'상관 {a.get("subclip_pearson",float("nan")):.4f} · MAE {a.get("subclip_mae",float("nan")):.4f} · 0.5 뒤집힘 {a.get("flip_at_0.5","—")}/{a.get("n","—")} ({a.get("flip_rate",0)*100:.2f}%)'
            verdict="제안 기준 통과 · 뒤집힘 한계에 근접"
            external=_variant(res,mod,qvar,"AIRTLab-VID-n697") or _variant(res,mod,qvar,"AIRTLab-cam1-n175")
            if external:
                ea=external["accuracy"]
                label="AIRTLab+VID n=697" if external.get("input")=="AIRTLab-VID-n697" else "AIRTLab cam1 n=175"
                fidelity=f' · MAE {ea.get("subclip_mae",float("nan")):.4f} / flip {ea.get("flip_at_0.5","—")} ({ea.get("flip_rate",0)*100:.2f}%)'
                metric+=f' · {label} acc {ea["accuracy"]*100:.1f}% / violent recall {ea["violent_recall"]*100:.1f}%{fidelity}'
                dyn=_variant(res,mod,"onnx-int8-dynamic",external.get("input")); da=(dyn or {}).get("accuracy",{})
                if da:
                    metric+=f' · Dynamic label-best acc {da["accuracy"]*100:.1f}% / recall {da["violent_recall"]*100:.1f}% / flip {da.get("flip_rate",0)*100:.2f}%'
                verdict="Static score fidelity best · dynamic label metrics lead but flip gate hold" if external.get("input")=="AIRTLab-VID-n697" else f'FP32 점수 보존 양호 · {label} recall 확인 필요'
        elif mod=="scene_split":
            fight=_variant(res,mod,qvar,"fight-30s"); fa=(fight or {}).get("accuracy",{})
            metric=f'pilot 코사인 {a.get("cos_mean",float("nan")):.4f} · fight F1 {fa.get("cut_f1_tol0.2",float("nan")):.3f} · 컷 수 {fa.get("cuts_fp32","—")}→{fa.get("cuts_variant","—")}'
            verdict="제안 기준 미통과 · 로컬 FP32 컷 수가 보고서와 불일치"
        else:
            metric=f'E4 평균 |Δ| {a.get("e4_score_abs_mean",float("nan")):.5f} · Top-1 일치 {a.get("top1_match",float("nan"))*100:.1f}% · gate 뒤집힘 {a.get("gate_flips_at_0.3","—")}/{a.get("n_patches","—")} ({a.get("gate_flip_rate",0)*100:.2f}%)'
            verdict="평균 오차 통과 · gate 뒤집힘 기준 미통과"
        runtime = next((r for r in res if mod == "video_score" and r.get("exp_id") == "B1.2" and r.get("variant") == "local-ort-int8-static-pc"), None)
        speed = "시간/RSS 미측정"
        if runtime:
            m=runtime["metrics"]
            speed=f'ARM64 1회: {m.get("stage_s",{}).get("video_score",float("nan")):.1f}s / RSS {m.get("rss_peak_mib",float("nan")):.0f} MiB (도입 판정 불가)'
        rows.append((title, f'{bsize:.1f} → {qsize:.1f} MiB' if bsize and qsize else "모델 크기 기록 없음", shrink, metric, verdict, speed))
    trs="".join(f'<tr><td><b>{esc(a)}</b></td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td>{esc(e)}</td><td>{esc(f)}</td></tr>' for a,b,c,d,e,f in rows)
    body=('<div class="table-wrap"><table class="mini-table"><thead><tr><th>대표 후보 (속도 순위 아님)</th><th>FP32 → int8 파일</th><th>파일 감소</th><th>FP32 대비 정확도 관찰</th><th>현재 판정</th><th>실행 성능</th></tr></thead><tbody>'+trs+'</tbody></table></div>')
    body += '<div class="notice">후보는 모델별 정확도·용량을 설명하는 대표 설정입니다. 외부 라벨 성능은 위에서 가장 큰 유효 입력을 표시합니다. FP32 점수 보존과 폭력 정답 탐지는 다른 질문이므로 각각 판정합니다. CLIP/YAMNet 영상 폭력 라벨 정확도는 측정할 수 없고, 세 후보를 묶은 Fusion 조합 실험도 없습니다.</div>'
    return sec("양자화 후보 3종 · 현재 가장 나은 기록", "모델별 정확도/파일 크기 대표 후보; 속도·메모리 1~3위가 아님", body)


def _flow_card(title, intro, nodes, mermaid):
    tiles=''.join(f'<div class="flow-node"><b>{esc(n)}</b><small>{esc(d)}</small></div>' for n,d in nodes)
    visual='<div class="flow-row">'+tiles+'</div>'
    source=f'<details><summary>Mermaid 소스 보기</summary><pre>{esc(mermaid)}</pre></details>'
    return f'<article class="flow-card"><h3>{esc(title)}</h3><p class="desc">{intro}</p>{visual}{source}</article>'


def s_architecture():
    cards=[]
    cards.append(_flow_card("R(2+1)D-18 · 영상 점수화", "Fusion의 Python 전처리·숏 점수 결합을 두고 모델 실행만 ONNX Runtime으로 바꾸는 것이 실험 경로입니다. Fusion 코드에는 아직 연결되지 않았습니다.",
        [("현재 Fusion", "프레임 추출 → preprocess_video"),("Torch R(2+1)D-18", "체크포인트 · 2-class logits"),("점수 결합", "softmax → subclip max → shot score"),("실험 변환", "ONNX FP32 → static QDQ INT8 per-channel")],
        "flowchart LR\n  V[숏 영상] --> P[visual.py: 16-frame sampling + preprocess_video]\n  P --> T[Torch R(2+1)D-18 checkpoint]\n  T --> O[2-class logits → softmax violent score]\n  O --> S[subclip scores → per-shot max]\n  T -. quantization experiment .-> X[ONNX FP32 export]\n  X --> Q[Static QDQ INT8, per-channel weights]\n  Q --> R[ONNX Runtime score; wrapper not integrated]"))
    cards.append(_flow_card("CLIP ViT-B/32 · 장면 경계 후보", "양자화 대상은 get_image_features의 image tower입니다. frame sampling, CLIP 전처리, 정규화, HSV 분기, 후보 병합·정밀화 로직은 그대로 두었습니다.",
        [("프레임", "0.2초 간격 · resize · CLIPProcessor"),("CLIP image tower", "vision_model + visual_projection"),("임베딩 판단", "L2 normalize · cosine 0.88 + HSV"),("후보 후처리", "merge → refine → cut times"),("실험 변환", "MatMul dynamic INT8; 일부 tail FP32")],
        "flowchart LR\n  V[Video frames] --> P[Sampling + CLIPProcessor + resize]\n  P --> T[CLIP ViT-B/32 vision_model + visual_projection]\n  T --> N[L2-normalized image embeddings]\n  N --> H[Cosine threshold 0.88 + HSV histogram rule]\n  H --> C[Merge candidates → refine cut locations]\n  T -. quantization experiment .-> Q[ONNX Runtime dynamic INT8 MatMul]\n  Q --> N\n  Q -. c3 keeps projection + last two MLP blocks FP32 .-> F[Mixed precision graph]"))
    cards.append(_flow_card("YAMNet · 음향 이벤트", "실험은 TensorFlow SavedModel을 ONNX로 변환해 점수를 대조했지만, 기존 Fusion은 여전히 TensorFlow Hub 경로를 씁니다.",
        [("입력", "ffmpeg · 16 kHz mono wav"),("현재 Fusion", "TF Hub YAMNet SavedModel"),("패치·이벤트", "0.96s patch / 0.48s hop · 5 target classes"),("Fusion gate", "visual score + audio score"),("실험 변환", "tf2onnx FP32 → dynamic INT8 → ORT")],
        "flowchart LR\n  V[Video/audio] --> A[ffmpeg extract 16 kHz mono wav]\n  A --> T[TensorFlow Hub YAMNet SavedModel]\n  T --> P[0.96s patches / 0.48s hop → target class scores]\n  P --> G[Fusion visual_and_audio gate]\n  T -. quantization experiment .-> X[tf2onnx → ONNX FP32]\n  X --> Q[ONNX Runtime dynamic INT8]\n  Q --> P\n  Q -. not wired into Fusion .-> U[Production path unchanged]"))
    body=''.join(cards)+'<div class="notice">점선은 연구용 변환·평가 경로입니다. 기존 Fusion의 모델 런타임을 바꾸거나 배포한 변경은 이번 실험에 포함되지 않았습니다.</div>'
    return sec("기존 Fusion 모델 구조와 양자화 실험 경로", "세 후보 모두 전처리·이벤트 규칙과 모델 실행부를 나눠 평가", body)


def s_combined_flow():
    nodes = [
        ("입력 영상", "기존 CLI / worker"),
        ("CLIP 장면 분할", "컷 → shot windows"),
        ("공통 오디오 추출", "16 kHz mono WAV"),
        ("시각·음성 병렬 분석", "R(2+1)D + Whisper"),
        ("YAMNet 음향 분석", "공통 WAV + shots → patches"),
        ("기존 이벤트 조립", "visual/audio gate"),
        ("기존 JSON 계약", "events + scores + timings"),
    ]
    mermaid = """flowchart LR
  I[입력 영상] --> CM{CLIP backend 선택 · 기본 Transformers}
  CM --> C[CLIPModel + CLIPProcessor]
  CM -. accuracy + Linux runtime gate 통과 .-> CQ[CLIP ONNX Runtime]
  C --> CUTS[기존 HSV·cosine·merge/refine → cuts]
  CQ --> CUTS
  CUTS --> VM{R(2+1)D backend 선택 · 기본 FP32}
  VM --> V[Torch checkpoint]
  VM -. accuracy + Linux runtime gate 통과 .-> VQ[ONNX Runtime static QDQ]
  V --> VS[숏별 visual score]
  VQ --> VS
  I --> A[오디오 추출: 16 kHz mono WAV]
  A --> W[Whisper 전사]
  A --> YM{YAMNet backend 선택 · 기본 TF Hub}
  CUTS --> YM
  YM --> Y[TensorFlow Hub SavedModel]
  YM -. accuracy + Linux runtime gate 통과 .-> YQ[ONNX Runtime INT8]
  Y --> AS[audio patch scores]
  YQ --> AS
  VS --> E[기존 Fusion 이벤트 조립 / visual·audio gate]
  W --> E
  AS --> E
  E --> J[기존 JSON 계약: events, windows, timings]
  J -. 결과 계약 유지 · manifest/hash 기록 .-> OUT[FP32 fallback 가능]
"""
    tiles = ''.join(f'<div class="flow-node"><b>{esc(n)}</b><small>{esc(d)}</small></div>' for n, d in nodes)
    visual = '<div class="flow-row">' + tiles + '</div>'
    source = f'<details open><summary>Mermaid 소스 (오프라인 흐름 그림)</summary><pre>{esc(mermaid)}</pre></details>'
    image = ('<figure class="architecture-figure"><img src="261129-02-quantization-system-flow.svg" '
             'alt="기존 Fusion 시스템과 양자화 실험 경로, 폭력 판정 및 환경 조건을 보여주는 흐름도">'
             '<figcaption>현재 구조와 양자화 후보 구조 비교. <a href="261129-02-quantization-system-flow.mmd">Mermaid 원문</a></figcaption></figure>')
    body = ('<div class="notice" style="border-color:#3268d5"><b>현재:</b> Torch / Transformers / TensorFlow 경로 사용. '
            '<b>제안:</b> 정확도와 Linux x86 runtime gate를 통과한 backend만 하나씩 ORT로 바꾸고, '
            '전처리·병렬 제어·이벤트 gate·JSON 결과 계약은 유지합니다. 점선은 아직 연결되지 않은 후보 경로입니다.</div>'
            + image + visual + source
            + '<p class="desc">SVG는 저장소 내부 파일이라 외부 CDN 없이 dashboard에 표시됩니다.</p>')
    return sec("전체 양자화 조합 흐름 · Mermaid", "전체 결과는 모델 하나로 합치는 방식이 아니라 통과 후보별 backend를 기존 Fusion 흐름에 단계적으로 연결", body)


def s_failures():
    rows=[
        ("A0 FP32 반복", "격리 컨테이너에서 CLIP 로드가 Hugging Face Hub를 조회했지만 DNS/네트워크가 차단되어 1·2·4·8·8초 재시도 3묶음(약 69초)이 추가됨", "HF_HUB_OFFLINE=1 / TRANSFORMERS_OFFLINE=1 설정 후 A0b 재측정"),
        ("CLIP c3 변환 시도", "ONNX 그래프에 Gemm 노드가 없는데 Gemm을 양자화 대상으로 지정해도 c2와 같은 파일이 만들어짐", "미사용 결과로 남기고 MatMul per-channel + 민감한 projection/tail 제외로 재구성"),
        ("YAMNet ONNX 변환", "macOS TensorFlow 2.20의 Grappler 가상 CPU 클러스터 종료에서 교착이 두 차례 발생", "가상 CPU cluster 설정을 변환 스크립트에 전달해 우회"),
        ("CLIP cut count reference", "같은 W4 환경·input SHA·model weight SHA에서 1cf4367 이전 코드와 현재 코드가 모두 14 cuts를 재현; 2026-11-18 reference는 12 cuts", "구현 최적화 변경은 원인이 아님. 옛 reference에 Git/library/model 지문이 없어 당시 원인은 복원 불가; B2.0 세 반복의 14 cuts를 current baseline으로 사용"),
        ("RWF Docker 재실행", "Docker ORT 1.23.2가 dynamic INT8 ConvInteger CPU kernel을 제공하지 않아 scoring 전에 중단", "기존 기록 ORT 1.32.0의 native ARM64에서 다시 실행; 400/400 성공, 기존 모델 SHA·혼동행렬 일치"),
        ("YAMNet gate 판정", "평균 오차는 작지만 임계 0.3에서 9/624 패치(1.44%)가 뒤집힘; 기준 양성은 11개", "제안 1% gate-flip 기준 초과. 표본 확장 전 도입 판정 보류"),
    ]
    trs=''.join(f'<tr><td><b>{esc(a)}</b></td><td>{esc(b)}</td><td>{esc(c)}</td></tr>' for a,b,c in rows)
    body=f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>작업</th><th>실패·문제 원인</th><th>후속 처리</th></tr></thead><tbody>{trs}</tbody></table></div>'
    return sec("실패·이상과 원인", "확인된 원인, 재현 결과, 과거 기록 복원 한계를 구분", body)


def s_followup_links():
    links=[("전체 결합 구조·실험 연혁·열린 결정", "../261128-01-quantization-integration-and-experiment-history.md"),
           ("폭력·비폭력 라벨 영상 실험 계획", "../../plans/261128-02-quantization-labeled-video-experiment-plan.md"),
           ("라벨 영상 실행 기록·판정", "../261128-02-quantization-labeled-video-experiment-record.md"),
           ("정확도 기준·라벨 검증", "../../plans/261125-01-quantization-accuracy-followup-plan.md"),
           ("양자화 실행 성능 비교", "../../plans/261125-02-quantization-runtime-followup-plan.md"),
           ("Fusion 통합·e2e 판정", "../../plans/261125-03-quantization-integration-followup-plan.md"),
           ("환경 미상 재측정 계획", "../../plans/261129-01-experiment-provenance-recheck-plan.md"),
           ("환경 미상 재측정 결과", "../261129-01-experiment-provenance/unknown-recheck-report.md"),
           ("CLIP reference 차이 진단 계획", "../../plans/261129-02-clip-reference-mismatch-diagnostic-plan.md"),
           ("CLIP reference 차이 원시 비교", "../261129-01-experiment-provenance/clip-reference-w4-detail-diagnostic.json")]
    body='<ul class="plan-links">'+''.join(f'<li><a href="{esc(p)}">{esc(label)}</a></li>' for label,p in links)+'</ul>'
    body+='<div class="notice">세 계획은 정확도 gate → 모델 단독 runtime → Fusion 통합 순입니다. 기존 실험 순서와 R(2+1)D 후속 계획의 측정 조건을 이어받습니다.</div>'
    return sec("아직 답을 내려면 필요한 일", "근거 없는 결론은 만들지 않고 선행 조건과 산출물을 나눔", body)


def build(res, fixture):
    css = "\n".join(line.rstrip() for line in re.search(r"<style>(.*?)</style>", OLD.read_text(encoding="utf-8"), re.S).group(1).splitlines()) if OLD.exists() else ""
    nreal = sum(1 for r in res if not r.get("_baseline"))
    banner = ('<div class="notice" style="border-color:#cc5962">합성 fixture 데이터입니다. 실제 결과가 아닙니다.</div>' if fixture
              else f'<div class="notice">측정 결과 {nreal}개 + 기준선 {"1개" if any(r.get("_baseline") for r in res) else "없음"}. 결과가 추가되면 다시 생성하세요.</div>')
    body = "".join([s_reading_guide(res), s_combined_flow(), s_experiment_story(res), s_failures(), s_speed_evidence(res),
                     s_candidate_shortlist(res), s_architecture(), s_status(status_rows(), res),
                     s_compare(res), s_series(res), s_overhead(res), s_accuracy(res), s_env(res), s_followup_links()])
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fusion 양자화 실험 대시보드</title><style>{css}
.tag{{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:2px 8px;font-size:11px;background:#f7f9fd}}
.chart{{width:100%;height:150px;display:block;background:#fafcff;border:1px solid var(--line);border-radius:10px}}
.legend{{display:flex;gap:14px;flex-wrap:wrap;font-size:11px;color:var(--muted);margin:6px 0 14px}}
.legend i{{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px}}
.notice{{border-left:4px solid var(--amber);background:#fff9ee;padding:12px 14px;border-radius:8px;color:#6b5320;font-size:12px;margin-top:14px}}
.table-wrap{{overflow:auto}}
.guide-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}}.guide-grid>div,.flow-card{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px}}
.guide-grid p,.flow-card .desc{{margin:6px 0 0}}.flow-card{{margin:12px 0}}.flow-row{{display:flex;align-items:stretch;gap:20px;overflow-x:auto;padding:14px 2px}}
.flow-node{{position:relative;flex:1 0 145px;min-height:76px;display:flex;flex-direction:column;justify-content:center;gap:5px;border:1px solid #b9c8df;border-radius:10px;padding:10px;background:#f7f9fd;font-size:12px}}
.flow-node:not(:last-child):after{{content:'→';position:absolute;right:-17px;color:#62738d;font-size:17px;font-weight:700}}
.flow-node small{{color:var(--muted);line-height:1.35}}.flow-card details{{margin-top:8px}}.flow-card pre{{white-space:pre-wrap;overflow:auto;background:#f6f7fa;padding:12px;border-radius:8px;font-size:11px}}
.architecture-figure{{margin:16px 0}}.architecture-figure img{{display:block;width:100%;height:auto;border:1px solid var(--line);border-radius:10px;background:#f8fafc}}.architecture-figure figcaption{{font-size:11px;color:var(--muted);margin-top:6px}}
.plan-links{{margin:0;padding-left:22px}}.plan-links li{{padding:5px}}
@media(max-width:640px){{.flow-node{{flex-basis:180px}}}}
</style></head><body><main class="wrap"><header class="hero"><div class="eyebrow">Fusion quantization experiments · #45</div>
<h1>양자화 실험: 품질은 비교했고, 통합은 gate 대기</h1><p>현재 Fusion 코드와 제안 결합 구조, 실험의 맥락·결과, 모델별 미완료 판정을 연결합니다.</p>
<div class="badges"><span class="badge">CPU 한도 4</span><span class="badge">{"FIXTURE" if fixture else "실측"}</span></div></header>
{banner}{body}</main></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixtures", action="store_true")
    ap.add_argument("--results", type=Path, default=REP)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.fixtures:
        res = [r for f in sorted(glob.glob(str(HERE / "fixtures/*.json"))) if (r := load_json(f))]
        out = a.out or HERE / "dashboard-fixture.html"
    else:
        res = load_results(a.results)
        out = a.out or REP / "dashboard.html"
    b = baseline()
    if b: res.insert(0, b)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(res, a.fixtures), encoding="utf-8")
    print("wrote", out, len(res), "results")


if __name__ == "__main__":
    main()
