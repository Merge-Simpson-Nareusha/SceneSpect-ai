import json
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from fusion import api, jobs, worker


class SubtitleDeploymentTest(unittest.TestCase):
    def setUp(self):
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        root = Path(contexts.enter_context(tempfile.TemporaryDirectory()))
        contexts.enter_context(patch.multiple(jobs, DATA_DIR=root, JOBS_DIR=root / "jobs",
                                              DB_PATH=root / "jobs.sqlite3"))
        contexts.enter_context(patch.dict("os.environ", {"FUSION_API_KEY": "test-only"}))
        contexts.enter_context(patch.object(api, "probe_duration", return_value=4))
        self.subtitle_calls = 0
        self.mode = "completed"
        contexts.enter_context(patch.object(worker.subprocess, "run", side_effect=self.run_process))

    def run_process(self, args, **kwargs):
        if args[2] == "fusion.run":
            if self.mode == "fusion_failed":
                raise subprocess.CalledProcessError(1, args)
            result_path = Path(args[args.index("--out") + 1])
            result = {"shots": [], "events": [], "settings": {}}
        else:
            self.assertEqual(args[2], "subtitle_proofread")
            self.subtitle_calls += 1
            if self.mode == "timeout":
                raise subprocess.TimeoutExpired(args, kwargs["timeout"])
            result_path = Path(args[args.index("--output") + 1]) / "subtitles.json"
            segment = {"start": 1.125, "end": 2.75, "text": "날씨가 조아요"}
            rows = []
            if self.mode != "all_unchecked":
                rows.append({**segment, "status": "suggestion", "suggested_text": "날씨가 좋아요"})
            if self.mode in {"partial", "all_unchecked"}:
                rows.append({**segment, "status": "not_checked"})
            result = {"segments": [segment], "proofreading": rows, "ocr_backend": "easyocr",
                      "spellcheck": {"status": "partial" if self.mode == "all_unchecked" else self.mode}}
        result_path.write_text(json.dumps(result), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0)

    def submit_and_run(self, requested=True):
        with TestClient(api.app, headers={"Authorization": "Bearer test-only"}) as client:
            response = client.post("/v1/analyses", files={"video": ("test.mp4", b"video")},
                                   data={"subtitle_proofread": "true"} if requested else None)
            self.assertEqual(response.status_code, 202)
            job = response.json()
            self.assertEqual(job["subtitle_status"], "pending" if requested else "not_requested")
            self.assertEqual(client.get(job["result_url"]).status_code, 409)
            worker.run_job(jobs.claim_next())
            state = client.get(job["status_url"]).json()
            self.assertEqual(state["subtitle_status"], jobs.get_job(job["analysis_id"])["subtitle_status"])
            return state, client.get(job["result_url"])

    def test_legacy_db_migration_preserves_existing_row(self):
        with sqlite3.connect(jobs.DB_PATH) as db:
            db.execute("CREATE TABLE analyses (id TEXT PRIMARY KEY, status TEXT NOT NULL, "
                       "filename TEXT NOT NULL, input_path TEXT NOT NULL, result_path TEXT NOT NULL, "
                       "error_code TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)")
            db.execute("INSERT INTO analyses VALUES ('old', 'succeeded', 'video.mp4', "
                       "'input', 'result', NULL, 'stamp', 'stamp')")
        jobs.initialize()
        jobs.initialize()
        saved = jobs.get_job("old")
        self.assertEqual(saved["subtitle_status"], "not_requested")
        self.assertEqual(saved["result_path"], "result")
        self.assertEqual(saved["status"], "succeeded")

    def test_service_upload_contract(self):
        with TestClient(api.app, headers={"Authorization": "Bearer test-only"}) as client:
            self.assertEqual(client.get("/ready").status_code, 503)
            jobs.mark_worker_heartbeat()
            self.assertEqual(client.get("/ready").status_code, 200)
            self.assertEqual(client.get("/v1/capabilities").json()["max_upload_bytes"], api.MAX_UPLOAD_BYTES)
            response = client.post("/v1/analyses", files={"video": ("test.mp4", b"video")},
                                   data={"external_id": "project:version", "subtitle_proofread": "true"})
            self.assertEqual(response.status_code, 202)
            job = response.json()
            self.assertEqual(job["external_id"], "project:version")
            self.assertEqual(client.get(job["status_url"]).json()["external_id"], "project:version")
            self.assertEqual(job["subtitle_status"], "pending")

    def test_opt_in_returns_subtitles(self):
        state, response = self.submit_and_run()
        self.assertEqual(state["subtitle_status"], "succeeded")
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["shots"], [])
        suggestion = result["subtitle_proofread"]["suggestions"][0]
        self.assertEqual(suggestion["suggested_text"], "날씨가 좋아요")
        self.assertEqual(suggestion["text"], "날씨가 조아요")
        self.assertEqual(suggestion["event_type"], "subtitle_typo_candidate")
        self.assertEqual((suggestion["start_ms"], suggestion["end_ms"]), (1125, 2750))
        self.assertEqual((suggestion["start"], suggestion["end"]), (1.125, 2.75))

    def test_omitted_option_retains_existing_job_flow(self):
        state, response = self.submit_and_run(requested=False)
        self.assertEqual(state["subtitle_status"], "not_requested")
        self.assertEqual(self.subtitle_calls, 0)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("subtitle_proofread", response.json())

    def test_partial_result_retains_successful_suggestions(self):
        self.mode = "partial"
        state, response = self.submit_and_run()
        self.assertEqual(state["subtitle_status"], "partial")
        self.assertEqual(len(response.json()["subtitle_proofread"]["suggestions"]), 1)

    def test_no_checked_segments_retains_ocr_text(self):
        self.mode = "all_unchecked"
        state, response = self.submit_and_run()
        self.assertEqual(state["subtitle_status"], "failed")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["subtitle_proofread"]["segments"][0]["text"], "날씨가 조아요")

    def test_subtitle_timeout_retains_fusion_result(self):
        self.mode = "timeout"
        state, response = self.submit_and_run()
        self.assertEqual(state["status"], "succeeded")
        self.assertEqual(state["subtitle_status"], "failed")
        self.assertEqual(response.json()["subtitle_proofread"]["error_code"], "subtitle_timeout")

    def test_fusion_failure_keeps_result_unavailable(self):
        self.mode = "fusion_failed"
        state, response = self.submit_and_run()
        self.assertEqual(state["status"], "failed")
        self.assertEqual(state["subtitle_status"], "failed")
        self.assertEqual(self.subtitle_calls, 0)
        self.assertEqual(response.status_code, 409)
