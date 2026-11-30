"""API schema/readiness and callback delivery checks (no models needed)."""

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["FUSION_API_KEY"] = "k"

from fusion import api, callback, jobs  # noqa: E402

AUTH = {"Authorization": "Bearer k"}
RESULT = {"video": "x", "duration_ms": 1000, "shots": [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}],
          "windows": [], "decode_failed_windows": [], "events": [], "suppressed_events": [],
          "speech_segments": [], "audio_patches": [], "audio_short_shots": [], "settings": {},
          "performance": {}, "worker_timing": {}, "future_key": 1}


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "DATA_DIR", tmp_path)
    monkeypatch.setattr(jobs, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(jobs, "DB_PATH", tmp_path / "jobs.sqlite3")
    monkeypatch.setenv("FUSION_RESULT_CALLBACK_URL", "https://be.example/hook")
    monkeypatch.setattr(callback, "URL", "https://be.example/hook")
    jobs.initialize()
    return tmp_path


def make_job(tmp, ext="be-1", status="succeeded", error=None):
    result = tmp / "result.json"
    result.write_text(json.dumps(RESULT))
    jobs.add_job("a" * 32, "video.mp4", tmp / "in.mp4", result, 5, ext)
    jobs.finish("a" * 32, status, error)
    return jobs.get_job("a" * 32)


def test_pull_result_keeps_unknown_keys_and_openapi_has_schema(env):
    make_job(env)
    with TestClient(api.app) as c:  # lifespan needs FUSION_API_KEY
        body = c.get(f"/v1/analyses/{'a' * 32}/result", headers=AUTH).json()
        assert body["future_key"] == 1 and body["video"] == "video.mp4"
        job = c.get(f"/v1/analyses/{'a' * 32}", headers=AUTH).json()
        assert job["external_id"] == "be-1" and job["callback_status"] == "pending"
        schemas = c.get("/openapi.json").json()["components"]["schemas"]
        assert {"AnalysisResult", "Event", "AnalysisJob", "Capabilities"} <= set(schemas)


def test_ready_and_capabilities(env):
    with TestClient(api.app) as c:
        assert c.get("/ready").status_code == 503  # no worker yet
        jobs.mark_worker_heartbeat()
        jobs.set_state("video_backend", "onnx-static-pc")
        jobs.set_state("video_model_sha256", "ab" * 32)
        assert c.get("/ready").json()["video_model_sha256"] == "ab" * 32
        assert c.get("/v1/capabilities").status_code == 401
        caps = c.get("/v1/capabilities", headers=AUTH).json()
        assert caps["callback_enabled"] and "/" not in json.dumps(caps["video_backend"])


def test_callback_success_payload_and_idempotency_key(env):
    job = make_job(env)
    seen = []
    assert callback.deliver_due(lambda p, key: seen.append((p, key)) or 204) == 1
    payload, key = seen[0]
    assert key == job["id"] and payload["event"] == "analysis.completed"
    assert payload["external_id"] == "be-1" and payload["result"]["future_key"] == 1
    assert jobs.get_job(job["id"])["callback_status"] == "delivered"
    assert callback.deliver_due(lambda *_: 500) == 0  # nothing left to send


def test_failed_job_payload_has_no_result(env):
    make_job(env, status="failed", error="analysis_failed")
    seen = []
    callback.deliver_due(lambda p, k: seen.append(p) or 200)
    assert seen[0]["status"] == "failed" and seen[0]["error_code"] == "analysis_failed"
    assert "result" not in seen[0]


def test_retry_then_permanent_failure(env):
    job = make_job(env)
    callback.deliver_due(lambda *_: 503)
    row = jobs.get_job(job["id"])
    assert row["callback_status"] == "pending" and row["callback_attempts"] == 1
    assert row["callback_next_at"] > jobs.now()  # backed off, not due yet
    assert callback.deliver_due(lambda *_: 200) == 0
    with jobs.connect() as db:
        db.execute("UPDATE analyses SET callback_next_at = ?", (jobs.now(),))
    callback.deliver_due(lambda *_: 400)  # permanent 4xx
    assert jobs.get_job(job["id"])["callback_status"] == "failed"
    assert jobs.get_job(job["id"])["status"] == "succeeded"  # analysis result untouched


def test_connection_error_is_retried(env):
    job = make_job(env)

    def boom(*_):
        raise TimeoutError

    callback.deliver_due(boom)
    assert jobs.get_job(job["id"])["callback_status"] == "pending"


def test_cleanup_skips_pending_callbacks(env):
    job = make_job(env)
    from datetime import datetime, timedelta, timezone
    assert jobs.cleanup_expired(datetime.now(timezone.utc) + timedelta(days=30)) == 0
    callback.deliver_due(lambda *_: 200)
    assert jobs.cleanup_expired(datetime.now(timezone.utc) + timedelta(days=30)) == 1


def test_upload_stores_external_id_and_rejects_bad_one(env, monkeypatch):
    monkeypatch.setattr(api, "probe_duration", lambda path: 1.0)
    with TestClient(api.app) as c:
        files = {"video": ("a.mp4", b"data", "video/mp4")}
        ok = c.post("/v1/analyses", headers=AUTH, files=files, data={"external_id": "be-9"})
        assert ok.status_code == 202 and ok.json()["external_id"] == "be-9"
        bad = c.post("/v1/analyses", headers=AUTH, files=files, data={"external_id": "../x y"})
        assert bad.status_code == 422
