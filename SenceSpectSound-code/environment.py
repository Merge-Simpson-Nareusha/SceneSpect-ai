"""Python·라이브러리·CPU/MPS 실행 환경 기록."""

from datetime import datetime
import importlib.metadata as metadata
import json
import os
import platform
import subprocess
import sys

from utils import save_json

from config import (
    OUT,
    START,
    VAD_OPTIONS,
    VIDEO_URL,
    WHISPER_OPTIONS,
)


def record_environment():
    """실제 Python·라이브러리 버전과 CPU/MPS 지원 상태를 기록합니다."""
    import torch
    import ctranslate2

    packages = {d.metadata["Name"]: d.version for d in metadata.distributions()}
    data = dict(
        recorded_at=datetime.now().astimezone().isoformat(),
        python=sys.version,
        platform=platform.platform(),
        machine=platform.machine(),
        cpu_count=os.cpu_count(),
        mps_built=torch.backends.mps.is_built(),
        mps_available=torch.backends.mps.is_available(),
        cpu_compute_types=sorted(ctranslate2.get_supported_compute_types("cpu")),
        ffmpeg=subprocess.check_output(["ffmpeg", "-version"], text=True).splitlines()[
            0
        ],
        packages=packages,
        url=VIDEO_URL,
        start=START,
        whisper_options=WHISPER_OPTIONS,
        vad_options=VAD_OPTIONS,
    )
    for key, name in [("ram_bytes", "hw.memsize"), ("cpu", "machdep.cpu.brand_string")]:
        p = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True)
        data[key] = p.stdout.strip() if p.returncode == 0 else "unavailable"
    save_json(OUT / "environment.json", data)
    (OUT / "requirements-lock.txt").write_text(
        "\n".join(f"{k}=={v}" for k, v in sorted(packages.items())) + "\n"
    )
    print(
        json.dumps(
            {k: v for k, v in data.items() if k != "packages"}, ensure_ascii=False
        ),
        flush=True,
    )
