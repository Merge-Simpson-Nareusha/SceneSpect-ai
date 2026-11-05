"""지정한 단일 유튜브 영상의 전사 및 텍스트 폭력성 분류 테스트."""
from pathlib import Path
import importlib.util
import subprocess
import sys

VIDEO_URL = "https://www.youtube.com/watch?v=P_oxx3_VpIY&list=RDP_oxx3_VpIY&start_radio=1"
ROOT = Path(__file__).resolve().parent


def main():
    if importlib.util.find_spec("yt_dlp") is None:
        raise SystemExit("먼저 실행: python -m pip install yt-dlp")
    folder = ROOT / "work" / "youtube_test"
    folder.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run([
        sys.executable, "-m", "yt_dlp", "--no-playlist", "-f", "bestaudio",
        "--extract-audio", "--audio-format", "wav",
        "--print", "after_move:filepath", "--no-simulate",
        "-o", str(folder / "%(id)s.%(ext)s"), VIDEO_URL,
    ], capture_output=True, text=True)
    if completed.returncode:
        raise SystemExit(completed.stderr)
    paths = [Path(line.strip()) for line in completed.stdout.splitlines() if line.strip().endswith(".wav")]
    if not paths or not paths[-1].is_file():
        raise SystemExit("추출한 WAV 파일을 찾지 못했습니다.")
    # 이 음성은 VAD가 전체 186초 중 약 1.6초만 감지했으므로 이 테스트만 VAD를 끈다.
    # 일반 run.py 실행의 기본 VAD 설정은 유지한다.
    print("이번 테스트: VAD 없이 전체 음성 전사 → 폭력성 분류", flush=True)
    subprocess.run([sys.executable, "-u", str(ROOT / "run.py"), "--input", str(paths[-1]), "--no-vad"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
