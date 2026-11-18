from datetime import datetime, timedelta, timezone

from fusion import jobs


def _add_job(job_id, status, updated_at):
    job_dir = jobs.JOBS_DIR / job_id
    job_dir.mkdir(parents=True)
    input_path = job_dir / "input.mp4"
    result_path = job_dir / "result.json"
    input_path.write_bytes(b"video")
    result_path.write_text("{}", encoding="utf-8")
    jobs.add_job(job_id, f"{job_id}.mp4", input_path, result_path, 20)
    with jobs.connect() as db:
        db.execute(
            "UPDATE analyses SET status = ?, updated_at = ? WHERE id = ?",
            (status, updated_at.isoformat(timespec="seconds"), job_id),
        )
    return job_dir


def test_cleanup_deletes_only_terminal_jobs_older_than_seven_days(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "DATA_DIR", tmp_path)
    monkeypatch.setattr(jobs, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(jobs, "DB_PATH", tmp_path / "jobs.sqlite3")
    jobs.initialize()
    now = datetime(2026, 11, 17, tzinfo=timezone.utc)

    expired = _add_job("expired", "succeeded", now - timedelta(days=8))
    recent = _add_job("recent", "failed", now - timedelta(days=6))
    active = _add_job("active", "running", now - timedelta(days=8))

    assert jobs.cleanup_expired(now=now) == 1

    assert not expired.exists()
    assert recent.exists() and jobs.get_job("recent")
    assert active.exists() and jobs.get_job("active")
    assert jobs.get_job("expired") is None
