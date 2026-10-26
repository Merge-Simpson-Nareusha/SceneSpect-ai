"""최초 실행 환경 준비. 표준 라이브러리만 사용합니다."""

import hashlib
import importlib.metadata
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent


def requirements_installed(requirements_path):
    """필요한 직접 의존성이 실제로 설치되어 있는지 확인합니다."""
    for line in requirements_path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"([\w.-]+)(?:\[[^]]+\])?==([^\s]+)", line)
        if match is None:
            return False
        name, expected = match.groups()
        try:
            if importlib.metadata.version(name).split("+", 1)[0] != expected:
                return False
        except importlib.metadata.PackageNotFoundError:
            return False
    return True


def find_python311():
    """설치된 Python 3.11을 찾습니다. Python 자체를 다운로드하지 않습니다."""
    candidates = [
        ROOT / ".venv/bin/python",
        shutil.which("python3.11"),
        Path.home() / ".local/bin/python3.11",
    ]
    for candidate in candidates:
        if not candidate or not Path(candidate).is_file():
            continue
        candidate = Path(candidate).resolve()
        result = subprocess.run(
            [
                str(candidate),
                "-c",
                "import sys; print(sys.version_info[:2] == (3, 11))",
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and result.stdout.strip() == "True":
            return str(candidate)
    raise SystemExit(
        "Python 3.11을 설치한 뒤 다시 실행하세요. 예: brew install python@3.11"
    )


def ensure_runtime(require_ffmpeg=True):
    """일치하는 가상환경은 재사용하고, 없으면 프로젝트 .venv를 준비합니다."""
    if sys.version_info[:2] != (3, 11):
        python = find_python311()
        os.execv(python, [python, str(ROOT / "transcribe_compare.py"), *sys.argv[1:]])

    if require_ffmpeg and shutil.which("ffmpeg") is None:
        raise SystemExit("FFmpeg가 필요합니다. macOS 설치: brew install ffmpeg")

    requirements = ROOT / "requirements.txt"
    if sys.prefix != sys.base_prefix and requirements_installed(requirements):
        return

    environment = ROOT / ".venv"
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        print("최초 실행: 프로젝트 가상환경을 생성합니다.", flush=True)
        venv.EnvBuilder(with_pip=True, symlinks=os.name != "nt").create(environment)

    version = subprocess.check_output(
        [str(python), "-c", "import sys; print(sys.version_info[:2] == (3, 11))"],
        text=True,
    ).strip()
    if version != "True":
        raise SystemExit(
            "프로젝트 .venv가 Python 3.11 환경이 아닙니다. .venv를 옮기고 다시 실행하세요."
        )

    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    stamp = environment / ".requirements.sha256"
    current_environment = Path(sys.prefix).resolve() == environment.resolve()
    installed = stamp.exists() and stamp.read_text().strip() == digest
    if current_environment and not requirements_installed(requirements):
        installed = False
    if not installed:
        print(
            "필요한 Python 패키지를 설치합니다. 최초 실행은 시간이 걸립니다.",
            flush=True,
        )
        subprocess.run(
            [str(python), "-m", "pip", "install", "-r", str(requirements)], check=True
        )
        stamp.write_text(digest, encoding="utf-8")

    if current_environment:
        return
    os.execv(
        str(python), [str(python), str(ROOT / "transcribe_compare.py"), *sys.argv[1:]]
    )
