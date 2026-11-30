"""Push finished analyses to the single BE endpoint fixed by server configuration."""

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

from . import jobs

URL = os.environ.get("FUSION_RESULT_CALLBACK_URL", "")
TOKEN = os.environ.get("FUSION_RESULT_CALLBACK_TOKEN", "")
TIMEOUT = float(os.environ.get("FUSION_RESULT_CALLBACK_TIMEOUT_SECONDS", "10"))
MAX_ATTEMPTS = int(os.environ.get("FUSION_RESULT_CALLBACK_MAX_ATTEMPTS", "8"))
SCHEMA_VERSION = "1.0"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def validate_config() -> None:
    """Worker start-up check. Unset URL means pull-only."""
    if not URL:
        return
    if not URL.startswith("https://"):
        raise SystemExit("FUSION_RESULT_CALLBACK_URL must be an https:// URL")
    if not TOKEN:
        raise SystemExit("FUSION_RESULT_CALLBACK_TOKEN is required with a callback URL")
    if TIMEOUT <= 0 or MAX_ATTEMPTS <= 0:
        raise SystemExit("Callback timeout and max attempts must be positive")


def build_payload(job: dict) -> dict:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "event": "analysis.completed" if job["status"] == "succeeded" else "analysis.failed",
        "analysis_id": job["id"],
        "external_id": job["external_id"],
        "status": job["status"],
    }
    if job["status"] == "succeeded":
        payload["result"] = jobs.load_result(job)
    else:
        payload["error_code"] = job["error_code"]  # never internal exceptions, paths, or logs
    return payload


def post(payload: dict, analysis_id: str) -> int:
    """HTTP status of the receiver; raises OSError for connection problems and timeouts."""
    request = urllib.request.Request(
        URL, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {TOKEN}",
                 "Idempotency-Key": analysis_id})
    try:
        with _opener.open(request, timeout=TIMEOUT) as response:
            return response.status
    except urllib.error.HTTPError as exc:  # also raised for unfollowed 3xx
        return exc.code


def _record(job_id: str, status: str, attempts: int, next_at: str | None) -> None:
    with jobs.connect() as db:
        db.execute(
            "UPDATE analyses SET callback_status = ?, callback_attempts = ?, callback_next_at = ? "
            "WHERE id = ?", (status, attempts, next_at, job_id))


def deliver_due(send=post) -> int:
    """Attempt every due callback once. Returns how many were delivered."""
    with jobs.connect() as db:
        rows = [dict(r) for r in db.execute(
            "SELECT * FROM analyses WHERE callback_status = 'pending' AND callback_next_at <= ?",
            (jobs.now(),))]
    delivered = 0
    for job in rows:
        attempts = job["callback_attempts"] + 1
        try:
            code = send(build_payload(job), job["id"])
        except (OSError, ValueError, json.JSONDecodeError):  # network trouble or unreadable result
            code = 599
        if 200 <= code < 300:
            _record(job["id"], "delivered", attempts, None)
            delivered += 1
        elif (code >= 500 or code in (408, 429)) and attempts < MAX_ATTEMPTS:
            delay = min(30 * 2 ** (attempts - 1), 3600)  # 30s, 60s, ... capped at 1h
            retry_at = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat(timespec="seconds")
            _record(job["id"], "pending", attempts, retry_at)
        else:
            print(f"Callback for {job['id']} failed permanently (status {code})", flush=True)
            _record(job["id"], "failed", attempts, None)
    return delivered
