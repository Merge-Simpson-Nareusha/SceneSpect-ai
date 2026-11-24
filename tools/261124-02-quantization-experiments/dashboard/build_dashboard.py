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
# 허용 기준은 config.json에 없다 -> 제안값(확정 아님). 상관 하한, MAE 상한, 뒤집힘 상한
PROPOSED = {"subclip_pearson": (">=", 0.95), "subclip_mae": ("<=", 0.05), "flip_at_0.5": ("<=", 0.02)}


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
    res = [r for f in sorted(glob.glob(str(rdir / "results/*.json"))) if (r := load_json(f)) and "metrics" in r]
    for f in sorted(glob.glob(str(rdir / "accuracy/*/*.json"))):  # 정확도 JSON: 스키마형이면 결과로, 평면 dict면 accuracy로
        a = load_json(f)
        if not isinstance(a, dict): continue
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


def s_status(rows):
    if not rows: return ""
    col = {"done": "#138a83", "doing": "#3268d5", "blocked": "#cc5962", "needs-user": "#d18a27", "todo": "#8290a7"}
    t = "".join(f'<tr><td><b>{esc(i)}</b></td><td>{esc(n)}</td><td><span class="tag" style="color:{col.get(s, "#555")}">{esc(s)}</span></td></tr>' for i, n, s in rows)
    return sec("1. 진행표", "status.md 파싱", f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>ID</th><th>작업</th><th>상태</th></tr></thead><tbody>{t}</tbody></table></div>')


def latest(res):
    d = {}
    for r in res:
        k = (r["module"], r["variant"], r["input"])
        if k not in d or r["run"] >= d[k]["run"]: d[k] = r
    return d


def s_compare(res):
    L = latest([r for r in res if r["metrics"].get("elapsed_s") is not None or r["metrics"].get("stage_s")])
    if not L: return sec("2. 모듈별 FP32 대 변종", "", empty("시간 결과 없음"))
    body = ""
    for (mod, inp) in sorted({(k[0], k[2]) for k in L}):
        vs = sorted([(k[1], r) for k, r in L.items() if k[0] == mod and k[2] == inp], key=lambda x: (x[0] != "fp32", x[0]))
        stages = [s for s in STAGE_NAME if any(s in r["metrics"].get("stage_s", {}) for _, r in vs)]
        mx = max([sum(r["metrics"].get("stage_s", {}).values()) or r["metrics"].get("elapsed_s", 0) for _, r in vs] + [1e-9])
        rowsh = ""
        for v, r in vs:
            ss = r["metrics"].get("stage_s", {})
            segs = "".join(f'<div class="fill" title="{STAGE_NAME[s]} {ss[s]:.1f}초" style="display:inline-block;height:100%;width:{ss[s] / mx * 100:.2f}%;background:{STAGE_COLOR[s]}"></div>' for s in stages if s in ss)
            if not ss: segs = f'<div class="fill" style="width:{r["metrics"].get("elapsed_s", 0) / mx * 100:.1f}%;background:{VCOL[0]}"></div>'
            m = r["metrics"]
            peak = m.get("cgroup_peak_mib") or m.get("rss_peak_mib")
            rowsh += (f'<div class="bar-row"><span class="bar-label">{esc(v)} <small>run {r["run"]}</small></span><div class="track" style="white-space:nowrap">{segs}</div>'
                      f'<span class="bar-value">{hms(m["elapsed_s"]) if "elapsed_s" in m else "—"} · {f"{peak / 1024:.2f} GiB" if peak else "—"}</span></div>')
        leg = "".join(f'<span><i style="background:{STAGE_COLOR[s]}"></i>{STAGE_NAME[s]}</span>' for s in stages)
        body += f'<h3>{esc(mod)} · {esc(inp)}</h3>{rowsh}<div class="legend">{leg}<span>값: 소요 · peak 메모리(cgroup 우선)</span></div>'
    return sec("2. 모듈별 FP32 대 변종", "단계 시간·peak 메모리, 변종이 없으면 FP32만", body)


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
    rows = ""
    for r in sorted((r for r in res if r.get("accuracy")), key=lambda r: (r["module"], r["variant"], r["run"])):
        a = r["accuracy"]
        def cell(k):
            if k not in a: return "<td>—</td>"
            op, th = PROPOSED[k]
            ok = a[k] >= th if op == ">=" else a[k] <= th
            return f'<td>{a[k]:.4f} <span class="tag" style="color:{"#138a83" if ok else "#cc5962"}">{"통과" if ok else "미달"}</span></td>'
        ci = f'{a["boot95_lo"]:.4f} ~ {a["boot95_hi"]:.4f}' if "boot95_lo" in a and "boot95_hi" in a else "—"
        pend = "" if all(k in a for k in PROPOSED) else ' <span class="tag">미결</span>'
        rows += f'<tr><td>{esc(r["module"])}</td><td>{esc(r["variant"])}</td><td>{esc(r["exp_id"])}</td>{cell("subclip_pearson")}{cell("subclip_mae")}{cell("flip_at_0.5")}<td>{ci}</td><td>{pend or "판정"}</td></tr>'
    if not rows: return sec("5. 정확도 Δ", "FP32 대비", empty("정확도 결과 없음 (미결)"))
    note = '<span class="tag">제안값</span> 기준: ' + ", ".join(f"{k} {op} {v}" for k, (op, v) in PROPOSED.items()) + " · config.json에 확정 기준 없음, 사용자 확정 필요."
    return sec("5. 정확도 Δ", "FP32 기준선 대비 · 상관/MAE/0.5 뒤집힘/부트스트랩 95%",
               f'<div class="table-wrap"><table class="mini-table"><thead><tr><th>모듈</th><th>변종</th><th>실험</th><th>상관</th><th>MAE</th><th>0.5 뒤집힘</th><th>부트스트랩 95%</th><th>판정</th></tr></thead><tbody>{rows}</tbody></table></div><div class="notice">{note}</div>')


def s_env(res):
    t = ""
    for r in sorted(res, key=lambda r: (r["exp_id"], r["module"], r["variant"], r["run"])):
        local = r.get("env") == "local-amd64"
        t += (f'<tr><td>{esc(r["exp_id"])}</td><td>{esc(r["module"])}/{esc(r["variant"])}</td><td>{r["run"]}</td><td>{esc(r.get("cache") or "—")}</td>'
              f'<td><span class="tag">{esc(r.get("env"))}</span>{" <b style=color:#cc5962>속도 결론 불가</b>" if local else ""}</td><td>{esc(r.get("cpu_limit", "—"))}</td></tr>')
    cnt = {}
    for r in res: cnt[(r["module"], r["variant"], r["input"])] = cnt.get((r["module"], r["variant"], r["input"]), 0) + 1
    runs = " · ".join(f'{m}/{v}/{i} {n}회' for (m, v, i), n in sorted(cnt.items()))
    return sec("6. 환경·실행 횟수", "local-amd64는 Apple 호스트 위 에뮬레이션이라 속도 결론 불가",
               f'<p class="desc">{esc(runs)}</p><div class="table-wrap"><table class="mini-table"><thead><tr><th>실험</th><th>모듈/변종</th><th>run</th><th>cache</th><th>env</th><th>CPU 한도</th></tr></thead><tbody>{t}</tbody></table></div>')


def build(res, fixture):
    css = re.search(r"<style>(.*?)</style>", OLD.read_text(encoding="utf-8"), re.S).group(1) if OLD.exists() else ""
    nreal = sum(1 for r in res if not r.get("_baseline"))
    banner = ('<div class="notice" style="border-color:#cc5962">합성 fixture 데이터입니다. 실제 결과가 아닙니다.</div>' if fixture
              else f'<div class="notice">측정 결과 {nreal}개 + 기준선 {"1개" if any(r.get("_baseline") for r in res) else "없음"}. 결과가 추가되면 다시 생성하세요.</div>')
    body = "".join([s_status(status_rows()), s_compare(res), s_series(res), s_overhead(res), s_accuracy(res), s_env(res)])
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
