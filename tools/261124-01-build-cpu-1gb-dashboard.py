#!/usr/bin/env python3
"""Build the 1GB-class CPU Fusion run dashboard (static HTML) from summary.json + result.json.

Style (CSS) is reused verbatim from the 261118 dashboard. Usage:
  python3 tools/261124-01-build-cpu-1gb-dashboard.py [--run DIR] [--pilot DIR] [--out FILE]
"""
import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "docs/reports/261118-01-fusion-experiment-dashboard.html"

# 단계 → (모델, 정밀도, 근거). 근거: fusion/shot_split/speech/audio_events 코드에 half()/autocast/float16 없음 → 기본 FP32
MODELS = {
    "scene_split": ("CLIP ViT-B/32 + HSV", "FP32", "PyTorch 기본 dtype, 양자화 설정 없음"),
    "video_score": ("R(2+1)D-18 (best_randomsplit.pt)", "FP32", "PyTorch 기본 dtype, 양자화 설정 없음"),
    "speech_transcription": ("Whisper medium + Silero VAD", "int8 (이미 양자화)", "faster-whisper compute_type=int8 → FP32 기준선 아님"),
    "audio_events": ("YAMNet (TensorFlow)", "FP32", "TF 기본 dtype, 양자화 설정 없음"),
}
STAGE_ORDER = ["scene_split", "audio_extract", "video_score", "speech_transcription", "audio_events", "event_assembly"]
STAGE_NAME = {"scene_split": "장면 분할", "audio_extract": "오디오 추출", "video_score": "영상 점수화",
              "speech_transcription": "음성 인식", "audio_events": "음향 이벤트", "event_assembly": "이벤트 조립"}
STAGE_COLOR = {"scene_split": "#3268d5", "audio_extract": "#138a83", "video_score": "#d18a27",
               "speech_transcription": "#7a5fc4", "audio_events": "#cc5962", "event_assembly": "#8290a7"}


def mem_mib(s):
    m = re.match(r"([\d.]+)\s*(GiB|MiB|KiB)", s)
    v = float(m.group(1))
    return v * {"GiB": 1024, "MiB": 1, "KiB": 1 / 1024}[m.group(2)]


def hms(sec):
    sec = int(round(sec))
    return f"{sec // 3600}시간 {sec % 3600 // 60}분" if sec >= 3600 else f"{sec // 60}분 {sec % 60}초"


def esc(x):
    return html.escape(str(x))


def line_svg(pts, xmax, ymax, color, h=150, w=1000, fill=True):
    if not pts:
        return ""
    path = " ".join(f"{x / xmax * w:.1f},{h - min(y, ymax) / ymax * (h - 4) - 2:.1f}" for x, y in pts)
    area = f'<polygon points="0,{h} {path} {w},{h}" fill="{color}22"/>' if fill else ""
    return f'{area}<polyline points="{path}" fill="none" stroke="{color}" stroke-width="1.6" vector-effect="non-scaling-stroke"/>'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path, default=ROOT / "docs/reports/261124-03-cpu-1gb-full")
    ap.add_argument("--pilot", type=Path, default=ROOT / "docs/reports/261124-02-pilot-5min")
    ap.add_argument("--out", type=Path, default=ROOT / "docs/reports/261124-04-cpu-1gb-dashboard.html")
    a = ap.parse_args()

    S = json.load(open(a.run / "summary.json"))
    R = json.load(open(a.run / "result.json"))
    P = json.load(open(a.pilot / "summary.json")) if (a.pilot / "summary.json").exists() else None
    info = json.load(open(ROOT / "data/261124-01-cpu-1gb/tas-sporting-42.info.json"))
    css = re.search(r"<style>(.*?)</style>", OLD.read_text(encoding="utf-8"), re.S).group(1)

    dur = R["duration_ms"] / 1000
    perf = R["performance"]
    run_s = perf["elapsed_ms"] / 1000
    stages = perf["stages"]
    t0 = S["running_observed_at_seconds"] + (R["worker_timing"]["subprocess_ms"] - perf["elapsed_ms"]) / 1000
    cpu = [(s["t"] - t0, float(s["cpu_percent"]), mem_mib(s["mem"])) for s in S["cpu_samples"]]
    limit = S["cpu_limit"] * 100
    peak_cpu = max(c[1] for c in cpu)
    peak_mem = max(c[2] for c in cpu)
    avg_cpu = sum(c[1] for c in cpu if 0 <= c[0] <= run_s) / max(1, sum(1 for c in cpu if 0 <= c[0] <= run_s))

    # 단계별 CPU/메모리
    rows, bars = [], []
    for k in STAGE_ORDER:
        st = stages.get(k)
        if not st:
            continue
        a_s, b_s, el = st["start_ms"] / 1000, st["end_ms"] / 1000, st["elapsed_ms"] / 1000
        inwin = [c for c in cpu if a_s <= c[0] <= b_s]
        avg = sum(c[1] for c in inwin) / len(inwin) if inwin else None
        pm = max((c[2] for c in inwin), default=None)
        m = MODELS.get(k)
        rows.append(
            f"<tr><td><b>{STAGE_NAME[k]}</b></td><td>{esc(m[0]) if m else '—'}</td>"
            f"<td>{('<span class=\"tag\">' + esc(m[1]) + '</span>') if m else '—'}</td>"
            f"<td>{hms(el) if el >= 1 else '<1초'}</td><td>{el / dur:.3f}×</td>"
            f"<td>{f'{avg:.0f}%' if avg is not None else '—'}</td><td>{f'{pm / 1024:.2f} GiB' if pm else '—'}</td>"
            f"<td style='font-size:11px;color:var(--muted)'>{esc(m[2]) if m else ''}</td></tr>"
        )
        bars.append((k, el))
    mx = max(e for _, e in bars) or 1
    bar_html = "".join(
        f'<div class="bar-row"><span class="bar-label">{STAGE_NAME[k]}'
        f'{" · " + esc(MODELS[k][0].split(" (")[0]) if k in MODELS else ""}</span>'
        f'<div class="track"><div class="fill" style="width:{e / mx * 100:.1f}%;background:{STAGE_COLOR[k]}"></div></div>'
        f'<span class="bar-value">{hms(e) if e >= 1 else "<1초"}</span></div>' for k, e in bars)

    # worker 시간축
    lanes = []
    for k in STAGE_ORDER:
        st = stages.get(k)
        if not st or st["elapsed_ms"] < 500:
            continue
        l = st["start_ms"] / 1000 / run_s * 100
        w = max(st["elapsed_ms"] / 1000 / run_s * 100, .4)
        lanes.append(f'<div class="wk-lane">{STAGE_NAME[k]}<small>{esc(MODELS[k][0]) if k in MODELS else ""}</small></div>'
                     f'<div class="wk-track"><div class="wk-box" style="left:{l:.2f}%;width:{w:.2f}%;background:{STAGE_COLOR[k]};border-color:{STAGE_COLOR[k]}" '
                     f'title="{STAGE_NAME[k]} {st["start_ms"] / 1000:.0f}~{st["end_ms"] / 1000:.0f}초"></div></div>')
    axis = "".join(f'<span style="left:{i * 10}%">{hms(run_s * i / 10)}</span>' for i in range(0, 11, 2))

    cpu_in = [c for c in cpu if c[0] >= 0]
    step = max(1, len(cpu_in) // 900)
    cpu_pts = [(c[0], c[1]) for c in cpu_in[::step]]
    mem_pts = [(c[0], c[2]) for c in cpu_in[::step]]
    xmax = max(c[0] for c in cpu_in)
    cpu_svg = line_svg(cpu_pts, xmax, max(limit * 1.1, peak_cpu * 1.05), "#3268d5")
    mem_svg = line_svg(mem_pts, xmax, peak_mem * 1.1, "#d18a27")
    limit_y = 150 - limit / max(limit * 1.1, peak_cpu * 1.05) * 146 - 2
    stage_bands = "".join(
        f'<rect x="{stages[k]["start_ms"] / 1000 / xmax * 1000:.1f}" y="0" width="{max(stages[k]["elapsed_ms"] / 1000 / xmax * 1000, 1):.1f}" height="150" fill="{STAGE_COLOR[k]}" opacity=".08"/>'
        for k in STAGE_ORDER if k in stages and stages[k]["elapsed_ms"] > 500)

    nshots, nwin = len(R["shots"]), len(R["windows"])
    ev = R["events"]
    top_audio = {}
    for p in R["audio_patches"]:
        top_audio.setdefault(p["label"], []).append(p["score"])
    audio_rows = "".join(f"<tr><td>{esc(l)}</td><td>{len(v)}</td><td>{max(v):.3f}</td></tr>"
                         for l, v in sorted(top_audio.items(), key=lambda x: -len(x[1]))[:6])
    sp_rows = "".join(f"<tr><td>{s['start_ms'] / 1000:.0f}s</td><td>{esc(s['text'])}</td></tr>" for s in R["speech_segments"][:12])
    win_rows = "".join(f"<tr><td>{w['shot_id']}</td><td>{w['start_ms'] / 1000:.0f}~{w['end_ms'] / 1000:.0f}s</td><td>{w['score']}</td></tr>"
                       for w in R["windows"][:10])

    pilot_note = ""
    if P:
        pilot_note = (f'<div class="stat"><span>5분 시험 실행 (같은 영상 10~15분)</span><strong>{P["worker_duration_observed_seconds"]:.0f}초 · '
                      f'{P["worker_duration_observed_seconds"] / 300:.2f}×</strong></div>')

    kpis = [
        ("전체 처리 시간", hms(S["end_to_end_observed_seconds"]), "API 제출 → succeeded"),
        ("영상 처리 배율", f"{run_s / dur:.2f}×", f"fusion.run {hms(run_s)} ÷ 영상 {hms(dur)}"),
        ("최고 메모리", f"{peak_mem / 1024:.1f} GiB", "docker stats 표본 최대 (한도 없음, VM 7.7 GiB)"),
        ("CPU 사용 (한도 %d%%)" % limit, f"평균 {avg_cpu:.0f}%", f"최대 {peak_cpu:.0f}% · 표본 {len(cpu)}개"),
    ]
    kpi_html = "".join(f'<article class="card kpi"><div class="label">{a_}</div><div class="value">{b_}</div><div class="sub">{c_}</div></article>' for a_, b_, c_ in kpis)

    doc = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fusion 1GB급 CPU 성능 대시보드</title><style>{css}
.tag{{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:2px 8px;font-size:11px;background:#f7f9fd}}
.chart{{width:100%;height:150px;display:block;background:#fafcff;border:1px solid var(--line);border-radius:10px}}
.legend{{display:flex;gap:14px;flex-wrap:wrap;font-size:11px;color:var(--muted);margin:6px 0}}
.legend i{{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px}}
.stat-list{{display:grid;gap:8px}}.stat{{display:flex;justify-content:space-between;gap:12px;font-size:13px;padding:8px 0;border-bottom:1px solid var(--line)}}
.notice{{border-left:4px solid var(--amber);background:#fff9ee;padding:12px 14px;border-radius:8px;color:#6b5320;font-size:12px;margin-top:14px}}
.table-wrap{{overflow:auto}}
</style></head><body><main class="wrap">
<header class="hero"><div class="eyebrow">Video + audio fusion · 1GB-class CPU run</div>
<h1>Fusion 1GB급 CPU 성능</h1>
<p>공개 라이선스(CC BY) 영상 1개를 API → worker 전체 Fusion 경로로 처리하고, 모델별 FP32 기준선을 정리했습니다. 양자화 전후 비교를 위한 기준 데이터입니다.</p>
<div class="badges"><span class="badge">{esc(S["video"].split("/")[-1])} · {S["video_bytes"] / 1e6:.0f} MB · {hms(dur)}</span>
<span class="badge">Apple M5 호스트 · Docker linux/amd64 에뮬레이션</span><span class="badge">CPU 한도 {S["cpu_limit"]}개 · CUDA=False</span><span class="badge">2026-11-24</span></div></header>

<div class="section-title"><h2>실행 요약</h2><p>조건 1회 · 단일 영상</p></div>
<section class="kpis">{kpi_html}</section>

<div class="section-title"><h2>모델별 FP32 기준선</h2><p>fusion.run 단계 계측 · 영상 길이 {hms(dur)} 기준</p></div>
<article class="card panel"><div class="table-wrap"><table class="mini-table"><thead><tr><th>단계</th><th>모델</th><th>정밀도</th><th>소요</th><th>영상 대비</th><th>평균 CPU</th><th>구간 최고 메모리</th><th>정밀도 근거</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<div class="notice">영상 점수화와 음성 인식은 병렬 실행이라 CPU·메모리는 두 모델이 함께 만든 값입니다. 모델 단독 점유량이 아닙니다. Whisper는 이미 int8이므로 FP32 기준선이 아니라 현재 구성 값이며, 양자화 대상 후보는 R(2+1)D·CLIP·YAMNet입니다. 속도·메모리 측정이고 정확도는 측정하지 않았습니다.</div></article>

<div class="section-title"><h2>단계별 소요 시간</h2><p>fusion.run {hms(run_s)}</p></div>
<section class="grid2"><article class="card panel"><h3>단계 소요</h3><div class="bars">{bar_html}</div></article>
<article class="card panel"><h3>관찰</h3><div class="stat-list">
<div class="stat"><span>숏 / 점수화 윈도 / 디코딩 실패</span><strong>{nshots} / {nwin} / {len(R["decode_failed_windows"])}</strong></div>
<div class="stat"><span>음성 구간 / 음향 패치</span><strong>{len(R["speech_segments"])} / {len(R["audio_patches"])}</strong></div>
<div class="stat"><span>최종 이벤트 / 억제 이벤트</span><strong>{len(ev)} / {len(R["suppressed_events"])}</strong></div>
<div class="stat"><span>큐 대기 / 업로드</span><strong>{S["queue_wait_observed_seconds"]:.1f}초 / {S["upload_and_queue_accept_seconds"]:.1f}초</strong></div>{pilot_note}</div></article></section>

<div class="section-title"><h2>Worker 시점별 흐름 · CPU·메모리</h2><p>시간축 정렬 (fusion.run 시작 추정 ±1초)</p></div>
<article class="card panel wk"><div class="wk-grid">{''.join(lanes)}</div><div class="wk-axis" style="margin-left:160px;position:relative;height:18px">{axis}</div>
<h3 style="margin-top:16px">CPU 사용률 (파랑) · 메모리 (주황)</h3>
<svg class="chart" viewBox="0 0 1000 150" preserveAspectRatio="none" role="img" aria-label="CPU 사용률과 메모리 시간축">{stage_bands}{cpu_svg}{mem_svg}<line x1="0" x2="1000" y1="{limit_y:.1f}" y2="{limit_y:.1f}" stroke="#cc5962" stroke-dasharray="5 4" stroke-width="1" vector-effect="non-scaling-stroke"/></svg>
<div class="legend"><span><i style="background:#3268d5"></i>CPU % (점선 = 한도 {limit}%)</span><span><i style="background:#d18a27"></i>메모리 (최대 {peak_mem / 1024:.2f} GiB)</span>
{''.join(f'<span><i style="background:{STAGE_COLOR[k]}"></i>{STAGE_NAME[k]}</span>' for k in STAGE_ORDER if k in stages and stages[k]["elapsed_ms"] > 500)}</div></article>

<div class="section-title"><h2>출력 요약</h2><p>속도 측정용 · 분류 정확도 검증 아님</p></div>
<section class="grid2"><article class="card panel"><h3>영상 점수화 윈도</h3><table class="mini-table"><thead><tr><th>숏</th><th>구간</th><th>score</th></tr></thead><tbody>{win_rows}</tbody></table>
<h3 style="margin-top:14px">음성 인식 (앞 12개)</h3><table class="mini-table"><tbody>{sp_rows}</tbody></table></article>
<article class="card panel"><h3>YAMNet 상위 라벨</h3><table class="mini-table"><thead><tr><th>라벨</th><th>패치</th><th>최고 점수</th></tr></thead><tbody>{audio_rows}</tbody></table></article></section>

<div class="section-title"><h2>실험 환경과 출처</h2></div>
<section class="grid2"><article class="card panel"><h3>입력 영상</h3><div class="stat-list">
<div class="stat"><span>제목</span><strong style="text-align:right">{esc(info["title"])}</strong></div>
<div class="stat"><span>채널</span><strong>{esc(info["channel"])}</strong></div>
<div class="stat"><span>라이선스</span><strong style="text-align:right">{esc(info.get("license", "CC BY"))}</strong></div>
<div class="stat"><span>URL</span><strong><a href="{esc(info["webpage_url"])}">{esc(info["id"])}</a></strong></div>
<div class="stat"><span>해상도 / 길이</span><strong>1280×720 · {hms(dur)}</strong></div></div></article>
<article class="card panel"><h3>환경</h3><div class="stat-list">
<div class="stat"><span>호스트</span><strong>Apple M5 · 10코어 · 16 GB</strong></div>
<div class="stat"><span>worker</span><strong>Docker amd64 에뮬레이션 · CPU {S["cpu_limit"]}</strong></div>
<div class="stat"><span>Whisper</span><strong>medium · int8 · CPU</strong></div>
<div class="stat"><span>게이트</span><strong>{esc(R["settings"]["gate"])}</strong></div>
<div class="stat"><span>CPU·메모리 표본</span><strong>docker stats ~2초 간격</strong></div></div></article></section>
<div class="notice">단일 영상·1회 측정입니다. M5 위의 amd64 에뮬레이션이라 Linux CPU 서버 성능으로 일반화할 수 없습니다. 캐시 상태·스레드 설정이 결과에 영향을 줍니다. CPU 한도(400%)를 넘는 표본은 docker stats 샘플링 오차로 보며, 음성 인식 결과 상당수가 "[(끄덕끄덕)]" 같은 비음성 표기라 전사 품질은 별도 검증이 필요합니다. YOLO26s/m-pose의 FP32 CPU 수치는 Fusion 경로 밖이며 <code>261117-03-cpu-model-benchmark.md</code>(YOLO26s 0.061초/이미지, YOLO26m-pose 0.200초/프레임)를 참고하세요.</div>
</main></body></html>"""
    a.out.write_text(doc, encoding="utf-8")
    print("wrote", a.out, len(doc))


if __name__ == "__main__":
    main()
