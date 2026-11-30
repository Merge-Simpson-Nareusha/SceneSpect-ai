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
from .schemas import AnalysisJob, AnalysisResult, Capabilities, ErrorResponse, Ready


MAX_UPLOAD_BYTES = int(os.environ.get("FUSION_MAX_UPLOAD_BYTES", str(2 * 1024**3)))
MAX_VIDEO_SECONDS = int(os.environ.get("FUSION_MAX_VIDEO_SECONDS", "7200"))
MAX_PENDING = int(os.environ.get("FUSION_MAX_PENDING", "20"))
ALLOWED_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".flv", ".wmv",
    ".mpg", ".mpeg", ".ts", ".mts", ".3gp",
}
bearer = HTTPBearer(auto_error=False)
EXTERNAL_ID_PATTERN = r"^[A-Za-z0-9._:-]{1,128}$"
AUTH_ERRORS = {401: {"model": ErrorResponse, "description": "Missing or invalid bearer token"}}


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
        "filename": job["filename"],
        "error_code": job["error_code"],
        "external_id": job["external_id"],
        "callback_status": job["callback_status"],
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


@app.get("/health", responses={503: {"model": ErrorResponse}})
def health() -> dict:
    try:
        with jobs.connect() as db:
            db.execute("SELECT 1")
        if not jobs.worker_is_alive():
            raise RuntimeError("Fusion worker is not responding")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Fusion service unavailable") from exc
    return {"status": "ok"}


def video_model() -> dict:
    return {"video_backend": jobs.get_state("video_backend"),
            "video_model_sha256": jobs.get_state("video_model_sha256")}


@app.get("/ready", response_model=Ready, responses={503: {"model": ErrorResponse}})
def ready() -> dict:
    """Readiness: DB reachable, worker heartbeat fresh, and the worker verified its model artifact."""
    try:
        model = video_model()
        if not jobs.worker_is_alive() or not model["video_model_sha256"]:
            raise RuntimeError("not ready")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Fusion service not ready") from exc
    return {"status": "ready", **model}


@app.get("/v1/capabilities", response_model=Capabilities, responses=AUTH_ERRORS,
         dependencies=[Depends(require_api_key)])
def capabilities() -> dict:
    return {
        "api_version": "v1",
        "result_schema_version": "1.0",
        **video_model(),
        "allowed_extensions": sorted(ALLOWED_EXTENSIONS),
        "max_upload_bytes": MAX_UPLOAD_BYTES,
        "max_video_seconds": MAX_VIDEO_SECONDS,
        "max_pending": MAX_PENDING,
        "callback_enabled": bool(os.environ.get("FUSION_RESULT_CALLBACK_URL")),
    }


@app.post("/v1/analyses", status_code=202, response_model=AnalysisJob,
          dependencies=[Depends(require_api_key)],
          responses={**AUTH_ERRORS,
                     **{c: {"model": ErrorResponse} for c in (400, 413, 415, 422, 429)}})
async def create_analysis(
    video: UploadFile = File(...),
    external_id: str | None = Form(None, pattern=EXTERNAL_ID_PATTERN,
                                   description="Optional BE job id echoed back in status and callback"),
) -> dict:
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
        jobs.add_job(job_id, filename, input_path, job_dir / "result.json", MAX_PENDING, external_id)
    except OverflowError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=429, detail="Analysis queue is full") from exc
    except BaseException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    finally:
        await video.close()

    return public_job(jobs.get_job(job_id))


@app.get("/v1/analyses/{analysis_id}", response_model=AnalysisJob,
         dependencies=[Depends(require_api_key)],
         responses={**AUTH_ERRORS, 404: {"model": ErrorResponse}})
def get_analysis(analysis_id: str) -> dict:
    job = jobs.get_job(analysis_id)
    if not job:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return public_job(job)


@app.get("/v1/analyses/{analysis_id}/result", response_model=AnalysisResult,
         response_model_exclude_unset=True, dependencies=[Depends(require_api_key)],
         responses={**AUTH_ERRORS, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
                    500: {"model": ErrorResponse}})
def get_result(analysis_id: str) -> dict:
    job = jobs.get_job(analysis_id)
    if not job:
        raise HTTPException(status_code=404, detail="Analysis not found")
    if job["status"] != "succeeded":
        raise HTTPException(status_code=409, detail=f"Analysis is {job['status']}")
    try:
        return jobs.load_result(job)
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="Analysis result is unavailable") from exc
