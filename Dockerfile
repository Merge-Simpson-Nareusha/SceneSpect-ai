FROM nvidia/cuda:12.6.3-cudnn-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PATH=/opt/venv/bin:$PATH \
    FUSION_DATA_DIR=/data \
    FUSION_CHECKPOINT=/models/r2plus1d18/best_randomsplit.pt \
    HF_HOME=/cache/huggingface \
    TFHUB_CACHE_DIR=/cache/tfhub \
    TF_CPP_MIN_LOG_LEVEL=2

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        cuda-cupti-12-6 ffmpeg libglib2.0-0 libgl1 python3.10 python3.10-venv \
    && rm -rf /var/lib/apt/lists/* \
    && python3.10 -m venv /opt/venv \
    && groupadd --gid 10001 fusion \
    && useradd --uid 10001 --gid fusion --create-home --shell /usr/sbin/nologin fusion \
    && mkdir -p /data /models /cache \
    && chown -R fusion:fusion /data /models /cache

COPY requirements-fusion-api.txt ./
RUN python -m pip install --no-cache-dir --no-deps \
        --index-url https://download.pytorch.org/whl/cu126 \
        torch==2.14.1 torchvision==0.29.1 \
    && python -m pip install --no-cache-dir --no-deps \
        --index-url https://pypi.nvidia.com \
        nvidia-cusparselt-cu12==0.7.1 nvidia-nvshmem-cu12==3.4.5 \
        nvidia-nccl-cu12==2.29.3 nvidia-nvjitlink-cu12==12.6.85 \
    && python -m pip install --no-cache-dir -r requirements-fusion-api.txt \
    && python -c "import torch; assert torch.__version__.split('+')[0] == '2.14.1'; assert torch.version.cuda == '12.6'"

COPY fusion ./fusion
COPY shot_split ./shot_split
COPY r2plus1d_training ./r2plus1d_training
COPY speech ./speech
COPY audio_events ./audio_events
COPY subtitle_proofread/*.py ./subtitle_proofread/

USER fusion
EXPOSE 8000
CMD ["uvicorn", "fusion.api:app", "--host", "0.0.0.0", "--port", "8000"]
