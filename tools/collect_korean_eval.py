"""한국어 CC 라이선스 영상 수집. python tools/collect_korean_eval.py --out data/korean-eval  (yt-dlp, ffmpeg 필요)"""
import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ASSUMPTION: 카테고리 비율은 임시값. 연출 폭력 18 : 격투·접촉 스포츠, 몸개그, 일상, 큰 소리 비폭력 42.
CATEGORIES = [
    ("fight", 18, ["영화 격투 장면", "한국 영화 액션 싸움", "드라마 싸움 장면", "사극 검술 액션", "스턴트 액션", "격투 예능 대결", "맨몸 격투씬"]),
    ("combat_sport", 6, ["복싱 스파링", "태권도 겨루기", "킥복싱 경기"]),
    ("contact_sport", 4, ["축구 몸싸움", "농구 몸싸움", "럭비 태클"]),
    ("slapstick", 6, ["예능 몸개그", "몰래카메라 비명", "코미디 따귀"]),
    ("calm", 14, ["브이로그", "뉴스 인터뷰", "요리 레시피", "토크쇼", "여행 브이로그"]),
    ("loud_negative", 12, ["축구 응원 함성", "콘서트 직캠 환호", "롤러코스터 비명", "박수 환호", "공사장 소음"]),
]
CLIP_SEC = 30  # WHY: 숏 3~10개가 나오는 길이. 길면 라벨링 부담, 짧으면 숏이 1개뿐이다.
HANGUL = re.compile("[가-힣]")
# CONSTRAINT: 실제 사건·미성년자·피해자가 있는 영상은 수집하지 않는다. 연출·스포츠·영화 장면만 쓴다.
EXCLUDE = re.compile("초등|중학|고등학|학폭|학교폭력|청소년|의식|사망|사건|피해|살인|실종|cctv|CCTV|폭행|사고|부상")


def pick_window(duration, length=CLIP_SEC):
    """원본 길이 → (시작, 끝) 초. 짧으면 전체, 길면 30% 지점부터 length초."""
    if duration <= length + 15:
        return 0, int(duration)
    start = min(int(duration * 0.3), int(duration) - length)
    return start, start + length


def is_usable(info, seen):
    """한국어 CC 영상만 통과. 라이브·너무 짧은 영상·중복 제외."""
    return (
        "Creative Commons" in (info.get("license") or "")
        and (HANGUL.search(info.get("title") or "") is not None or (info.get("language") or "").startswith("ko"))
        and EXCLUDE.search(f"{info.get('title') or ''} {info.get('description') or ''}"[:300]) is None
        and (info.get("duration") or 0) >= 20
        and not info.get("is_live")
        and info.get("id") not in seen
    )


def _yt(*args):
    return subprocess.run([sys.executable, "-m", "yt_dlp", "--no-warnings", *args], capture_output=True, text=True)


def search(query, limit=25):
    url = f"https://www.youtube.com/results?search_query={query}&sp=EgIwAQ%253D%253D"  # sp: 크리에이티브 커먼즈 필터
    out = _yt(url, "--flat-playlist", "--playlist-end", str(limit), "--print", "%(id)s").stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def info_of(video_id):
    out = _yt("--dump-json", "--skip-download", f"https://www.youtube.com/watch?v={video_id}").stdout
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {}


def download(info, start, end, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    stem = dest.with_suffix("")
    _yt("-f", "bv*[height<=480]+ba/b[height<=480]", "--download-sections", f"*{start}-{end}",
        "--force-keyframes-at-cuts", "--merge-output-format", "mp4", "-o", f"{stem}.%(ext)s",
        f"https://www.youtube.com/watch?v={info['id']}")
    return dest.exists()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("data/korean-eval"))
    a = p.parse_args()
    manifest_path = a.out / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    seen = {m["video_id"] for m in manifest}
    for category, quota, queries in CATEGORIES:
        have = sum(m["category"] == category for m in manifest)
        per_query = -(-quota // len(queries))  # WHY: 첫 검색어가 쿼터를 다 채워 한 종류만 모이는 것을 막는다.
        for query in queries:
            if have >= quota:
                break
            ids = [i for i in search(query) if i not in seen]
            with ThreadPoolExecutor(max_workers=6) as pool:
                infos = list(pool.map(info_of, ids))
            picked = []
            for info in infos:
                if have + len(picked) >= quota or len(picked) >= per_query:
                    break
                if info and is_usable(info, seen | {i["id"] for i in picked}):
                    picked.append(info)
            base = max([int(m["clip_id"][1:]) for m in manifest], default=0)
            jobs = [(f"K{base + n:03d}", info, *pick_window(info["duration"])) for n, info in enumerate(picked, 1)]
            with ThreadPoolExecutor(max_workers=4) as pool:  # WHY: 다운로드가 병목이라 병렬로 받는다.
                done = list(pool.map(lambda j: download(j[1], j[2], j[3], a.out / "videos" / f"{j[0]}.mp4"), jobs))
            for (clip_id, info, start, end), ok in zip(jobs, done):
                if not ok:
                    continue
                seen.add(info["id"])
                have += 1
                manifest.append({
                    "clip_id": clip_id, "category": category, "query": query, "video_id": info["id"],
                    "source_url": f"https://www.youtube.com/watch?v={info['id']}", "title": info.get("title"),
                    "channel": info.get("channel"), "license": info.get("license"), "language": info.get("language"),
                    "source_duration": info["duration"], "start_s": start, "end_s": end, "file": f"videos/{clip_id}.mp4",
                })
                manifest_path.parent.mkdir(parents=True, exist_ok=True)
                manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"{clip_id} [{category}] {info.get('title')}", flush=True)
    print(f"수집 {len(manifest)}개 → {manifest_path}")


if __name__ == "__main__":
    main()
