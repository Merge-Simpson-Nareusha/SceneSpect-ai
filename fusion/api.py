"""Asynchronous HTTP facade for the existing Fusion video analysis pipeline."""

import hmac
import json
import math
import os
import re
import shutil
import subprocess
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import jobs
from .timeline import to_ms


MAX_UPLOAD_BYTES = int(os.environ.get("FUSION_MAX_UPLOAD_BYTES", str(2 * 1024**3)))
MAX_VIDEO_SECONDS = int(os.environ.get("FUSION_MAX_VIDEO_SECONDS", "7200"))
MAX_PENDING = int(os.environ.get("FUSION_MAX_PENDING", "20"))
ALLOWED_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".wmv",
    ".mpg", ".mpeg", ".ts", ".mts", ".3gp",
}
bearer = HTTPBearer(auto_error=False)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not os.environ.get("FUSION_API_KEY"):
        raise RuntimeError("FUSION_API_KEY must be configured before starting the API")
    if MAX_UPLOAD_BYTES <= 0 or MAX_VIDEO_SECONDS <= 0 or MAX_PENDING <= 0:
        raise RuntimeError("Fusion upload, duration, and queue limits must be positive")
    jobs.initialize()
    yield


app = FastAPI(title="Fusion Analysis API", docs_url="/docs", redoc_url=None,
              openapi_url="/openapi.json", lifespan=lifespan)


async def require_api_key(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> None:
    expected = os.environ.get("FUSION_API_KEY", "")
    supplied = credentials.credentials if credentials else ""
    if not expected or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Invalid bearer token",
                            headers={"WWW-Authenticate": "Bearer"})


def public_job(job: dict) -> dict:
    return {
        "analysis_id": job["id"],
        "status": job["status"],
        "subtitle_status": job["subtitle_status"],
        "external_id": job["external_id"],
        "filename": job["filename"],
        "error_code": job["error_code"],
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
        "status_url": f"/v1/analyses/{job['id']}",
        "result_url": f"/v1/analyses/{job['id']}/result",
    }


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    try:
        metadata = json.loads(result.stdout) if result.returncode == 0 else {}
        duration = float(metadata["format"]["duration"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Video duration could not be read") from exc
    if (not math.isfinite(duration) or duration <= 0 or
            not any(stream.get("codec_type") == "video" for stream in metadata.get("streams", []))):
        raise ValueError("Video duration could not be read")
    return duration


@app.get("/health")
@app.get("/ready")
def health() -> dict:
    try:
        with jobs.connect() as db:
            db.execute("SELECT 1")
        if not jobs.worker_is_alive():
            raise RuntimeError("Fusion worker is not responding")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Fusion service unavailable") from exc
    return {"status": "ok"}


@app.get("/v1/capabilities", dependencies=[Depends(require_api_key)])
def capabilities() -> dict:
    return {"max_upload_bytes": MAX_UPLOAD_BYTES}


@app.post("/v1/analyses", status_code=202, dependencies=[Depends(require_api_key)])
async def create_analysis(video: UploadFile = File(...),
                          subtitle_proofread: bool = Form(False),
                          external_id: str = Form("", max_length=200)) -> dict:
    suffix = Path((video.filename or "").replace("\\", "/")).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported video file extension")
    if jobs.pending_count() >= MAX_PENDING:
        raise HTTPException(status_code=429, detail="Analysis queue is full")

    job_id = uuid.uuid4().hex
    job_dir = jobs.JOBS_DIR / job_id
    job_dir.mkdir(parents=True)
    filename = Path((video.filename or "video").replace("\\", "/")).name
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)[:180] or f"video{suffix}"
    input_path = job_dir / f"input{suffix}"
    temporary_path = job_dir / ".uploading"
    size = 0

    try:
        with temporary_path.open("wb") as out:
            while chunk := await video.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Video exceeds upload size limit")
                out.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="Uploaded video is empty")
        temporary_path.replace(input_path)
        try:
            duration = await run_in_threadpool(probe_duration, input_path)
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Uploaded file is not a readable video") from exc
        if duration > MAX_VIDEO_SECONDS:
            raise HTTPException(status_code=413, detail="Video exceeds maximum duration")
        jobs.add_job(job_id, filename, input_path, job_dir / "result.json", MAX_PENDING,
                     subtitle_proofread=subtitle_proofread, external_id=external_id)
    except OverflowError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=429, detail="Analysis queue is full") from exc
    except BaseException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    finally:
        await video.close()

    return public_job(jobs.get_job(job_id))


@app.get("/v1/analyses/{analysis_id}", dependencies=[Depends(require_api_key)])
def get_analysis(analysis_id: str) -> dict:
    job = jobs.get_job(analysis_id)
    if not job:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return public_job(job)


@app.get("/v1/analyses/{analysis_id}/result", dependencies=[Depends(require_api_key)])
def get_result(analysis_id: str) -> dict:
    job = jobs.get_job(analysis_id)
    if not job:
        raise HTTPException(status_code=404, detail="Analysis not found")
    if job["status"] != "succeeded":
        raise HTTPException(status_code=409, detail=f"Analysis is {job['status']}")
    try:
        result = json.loads(Path(job["result_path"]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="Analysis result is unavailable") from exc
    add_subtitle_timeline(result)
    result["video"] = job["filename"]
    return result


def add_subtitle_timeline(result: dict) -> None:
    """Expose subtitle seek positions for both new and previously saved results."""
    proofread = result.get("subtitle_proofread")
    if not isinstance(proofread, dict) or not isinstance(proofread.get("suggestions"), list):
        return
    for suggestion in proofread["suggestions"]:
        if not isinstance(suggestion, dict):
            continue
        start, end = suggestion.get("start"), suggestion.get("end")
        if not (type(start) in (int, float) and type(end) in (int, float)
                and 0 <= start < end <= 2**53 / 1000):
            continue
        start_ms, end_ms = to_ms(start), to_ms(end)
        suggestion.update(event_type="subtitle_typo_candidate",
                          start_ms=start_ms, end_ms=max(start_ms + 1, end_ms))
