import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from fusion import be_client, jobs, worker


@pytest.fixture
def be(monkeypatch):
    """로컬 BE 스텁. statuses를 순서대로 응답하고 마지막 값을 반복한다."""
    calls, statuses = [], [200]

    class Handler(BaseHTTPRequestHandler):
        def do_PUT(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append((self.path, body))
            code = statuses.pop(0) if len(statuses) > 1 else statuses[0]
            self.send_response(code)
            self.send_header("Retry-After", "0")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(be_client, "BASE_URL", f"http://127.0.0.1:{server.server_port}/api/v1")
    monkeypatch.setattr(be_client.time, "sleep", lambda _: None)
    yield calls, statuses
    server.shutdown()


def test_send_result_puts_payload_to_fusion_result_path(be):
    calls, _ = be
    be_client.send_result("ana_1", {"schema_version": "1.0"})
    assert calls == [("/api/v1/analyses/ana_1/fusion-result", {"schema_version": "1.0"})]


def test_retries_503_then_succeeds(be):
    calls, statuses = be
    statuses[:] = [503, 429, 201]
    be_client.send_result("ana_1", {})
    assert len(calls) == 3


def test_permanent_4xx_is_not_retried(be):
    calls, statuses = be
    statuses[:] = [404]
    with pytest.raises(be_client.DeliveryError) as exc:
        be_client.send_result("ana_1", {})
    assert exc.value.code == "be_http_404" and len(calls) == 1


def test_gives_up_after_attempts_on_5xx(be):
    calls, statuses = be
    statuses[:] = [500]
    with pytest.raises(be_client.DeliveryError) as exc:
        be_client.send_result("ana_1", {})
    assert exc.value.code == "be_http_500" and len(calls) == be_client.RESULT_ATTEMPTS


def test_unreachable_host(monkeypatch):
    monkeypatch.setattr(be_client, "BASE_URL", "http://127.0.0.1:9/api/v1")
    monkeypatch.setattr(be_client.time, "sleep", lambda _: None)
    with pytest.raises(be_client.DeliveryError) as exc:
        be_client.send_result("ana_1", {})
    assert exc.value.code == "be_unreachable"


def test_report_progress_never_raises(monkeypatch):
    monkeypatch.setattr(be_client, "BASE_URL", "http://127.0.0.1:9/api/v1")
    monkeypatch.setattr(be_client.time, "sleep", lambda _: None)
    be_client.report_progress("ana_1", "running", {"scene_split": "running"})


def test_report_progress_body(be):
    calls, _ = be
    be_client.report_progress("ana_1", "failed", {"scene_split": "done"}, "analysis_failed")
    path, body = calls[0]
    assert path == "/api/v1/analyses/ana_1/fusion-progress"
    assert body["status"] == "failed" and body["error_code"] == "analysis_failed"
    assert body["stages"] == {"scene_split": "done"}


RAW = {
    "shots": [{"shot_id": "S0001", "start_ms": 0, "end_ms": 1000}],
    "events": [], "suppressed_events": [],
    "settings": {"analysis_unit": "shot", "threshold": 0.5},
    "video": "/secret/path.mp4", "worker_timing": {},
}


def _job(tmp_path, monkeypatch, be_id):
    monkeypatch.setattr(jobs, "DATA_DIR", tmp_path)
    monkeypatch.setattr(jobs, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(jobs, "DB_PATH", tmp_path / "jobs.sqlite3")
    jobs.initialize()
    jobs.add_job("j1", "a.mp4", tmp_path / "a.mp4", tmp_path / "r.json", 20, be_id)
    return jobs.get_job("j1")


def test_deliver_sends_service_contract_without_media_info(tmp_path, monkeypatch, be):
    calls, _ = be
    assert worker.deliver(_job(tmp_path, monkeypatch, "ana_1"), RAW) is None
    _, body = calls[0]
    assert body["schema_version"] == "1.0" and "video" not in body
    assert jobs.get_job("j1")["delivery_status"] == "delivered"


def test_deliver_failure_is_recorded(tmp_path, monkeypatch, be):
    _, statuses = be
    statuses[:] = [404]
    assert worker.deliver(_job(tmp_path, monkeypatch, "ana_1"), RAW) == "result_delivery_failed"
    job = jobs.get_job("j1")
    assert (job["delivery_status"], job["delivery_error"]) == ("failed", "be_http_404")


def test_deliver_skipped_without_base_url_or_be_id(tmp_path, monkeypatch):
    monkeypatch.setattr(be_client, "BASE_URL", "")
    assert worker.deliver(_job(tmp_path, monkeypatch, "ana_1"), RAW) is None
    assert jobs.get_job("j1")["delivery_status"] == "skipped"
    jobs.add_job("j2", "b.mp4", tmp_path / "b.mp4", tmp_path / "r2.json", 20)
    assert worker.deliver(jobs.get_job("j2"), RAW) is None
    assert jobs.get_job("j2")["delivery_status"] is None
