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
        note = '<div class="notice">기준선 = 261124-02-pilot-5min 1회(배율 분모). scene_split 행이 run마다 비슷한 배율이면 환경 효과로 일정하다는 뜻이며 편차 범위를 함께 본다.</div>' if ref else ""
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
        th = "".join(f'<th>{esc(k)}<br><small>{esc(ALIAS.get(k, k))} {op} {v}</small></th>' for k, op, v in cr)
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
    body += '<div class="notice">정확도 JSON은 시간 지표가 없다(속도 결론에 사용 금지). R(2+1)D 뒤집힘은 JSON의 flip_rate(비율)로 판정하며 flip_at_0.5는 건수다. 전체 sub-clip 기준(official_57 아님). 시험 표본·FP32 기준 흔들림은 status.md 참고.</div>'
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


def build(res, fixture):
    css = re.search(r"<style>(.*?)</style>", OLD.read_text(encoding="utf-8"), re.S).group(1) if OLD.exists() else ""
    nreal = sum(1 for r in res if not r.get("_baseline"))
    banner = ('<div class="notice" style="border-color:#cc5962">합성 fixture 데이터입니다. 실제 결과가 아닙니다.</div>' if fixture
              else f'<div class="notice">측정 결과 {nreal}개 + 기준선 {"1개" if any(r.get("_baseline") for r in res) else "없음"}. 결과가 추가되면 다시 생성하세요.</div>')
    body = "".join([s_status(status_rows(), res), s_compare(res), s_series(res), s_overhead(res), s_accuracy(res), s_env(res)])
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fusion 양자화 실험 대시보드</title><style>{css}
.tag{{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:2px 8px;font-size:11px;background:#f7f9fd}}
.chart{{width:100%;height:150px;display:block;background:#fafcff;border:1px solid var(--line);border-radius:10px}}
.legend{{display:flex;gap:14px;flex-wrap:wrap;font-size:11px;color:var(--muted);margin:6px 0 14px}}
.legend i{{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px}}
.notice{{border-left:4px solid var(--amber);background:#fff9ee;padding:12px 14px;border-radius:8px;color:#6b5320;font-size:12px;margin-top:14px}}
.table-wrap{{overflow:auto}}
</style></head><body><main class="wrap"><header class="hero"><div class="eyebrow">Fusion quantization experiments · #45</div>
<h1>Fusion 양자화 실험 대시보드</h1><p>모듈별 FP32 기준선과 양자화 변종의 시간·메모리·정확도를 비교합니다.</p>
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
