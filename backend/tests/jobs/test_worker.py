import sqlite3
import threading
import time
from uuid import uuid4

import pytest

from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import STEP_KEYS, create_job, ensure_running, fail_job, get_job
from hoopshelf.ingest.errors import IngestError
from hoopshelf.jobs import worker as worker_module
from hoopshelf.jobs.worker import Worker


def enqueue(conn):
    job_id = uuid4().hex
    with transaction(conn):
        create_job(conn, job_id=job_id, kind="ingest", step_keys=STEP_KEYS[:2])
    return job_id


def make_worker(tmp_path, handler, **kwargs):
    return Worker(tmp_path / "test.db", {"ingest": handler}, **kwargs)


def wait_for_job_threads_to_end():
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if not any(t.name.startswith("hoopshelf-job-") for t in threading.enumerate()):
            return
        time.sleep(0.01)
    raise AssertionError("job thread still running")


def test_run_pending_stores_handler_result(conn, tmp_path):
    job_id = enqueue(conn)

    ran = make_worker(tmp_path, lambda _conn, _job: {"pattern_id": 3}).run_pending()

    job = get_job(conn, job_id)
    assert ran == 1
    assert (job.state, job.result) == ("done", {"pattern_id": 3})


def test_ingest_error_fails_job_with_code_and_active_step(conn, tmp_path):
    job_id = enqueue(conn)

    def handler(_conn, _job):
        raise IngestError("damaged_zip")

    make_worker(tmp_path, handler).run_pending()

    job = get_job(conn, job_id)
    assert job.state == "failed"
    assert job.error == {"code": "damaged_zip", "params": {}}
    assert job.steps[0].state == "failed"


def test_unexpected_error_fails_job_as_internal_error(conn, tmp_path, caplog):
    job_id = enqueue(conn)

    def handler(_conn, _job):
        raise RuntimeError("boom")

    make_worker(tmp_path, handler).run_pending()

    assert get_job(conn, job_id).error == {"code": "internal_error", "params": {}}
    assert "boom" in caplog.text


def test_abandoned_job_keeps_the_outcome_it_already_has(conn, tmp_path):
    job_id = enqueue(conn)

    def handler(handler_conn, job):
        with transaction(handler_conn):
            fail_job(handler_conn, job.id, "timed_out")
        with transaction(handler_conn):
            ensure_running(handler_conn, job.id)
        return {"unreachable": True}

    make_worker(tmp_path, handler).run_pending()

    job = get_job(conn, job_id)
    assert (job.state, job.error["code"], job.result) == ("failed", "timed_out", None)


def test_timeout_fails_job_and_next_job_still_runs(conn, tmp_path):
    slow_id = enqueue(conn)
    quick_id = enqueue(conn)
    release = threading.Event()

    def handler(_conn, job):
        if job.id == slow_id:
            release.wait(5)
            return {"late": True}
        return {"quick": True}

    worker = make_worker(tmp_path, handler, job_timeout_seconds=0.2)
    try:
        ran = worker.run_pending()
    finally:
        release.set()
    wait_for_job_threads_to_end()

    slow = get_job(conn, slow_id)
    assert ran == 2
    assert (slow.state, slow.error["code"], slow.result) == ("failed", "timed_out", None)
    assert get_job(conn, quick_id).result == {"quick": True}


def test_started_worker_recovers_interrupted_jobs_and_processes_woken_jobs(conn, tmp_path):
    interrupted_id = enqueue(conn)
    with transaction(conn):
        conn.execute("UPDATE jobs SET state = 'running' WHERE id = ?", (interrupted_id,))
    done = threading.Event()

    def handler(_conn, _job):
        done.set()
        return {}

    worker = make_worker(tmp_path, handler, poll_seconds=0.05)
    worker.start()
    try:
        assert done.wait(2)
        woken_id = enqueue(conn)
        worker.wake()
        deadline = time.monotonic() + 2
        while get_job(conn, woken_id).state != "done" and time.monotonic() < deadline:
            time.sleep(0.01)
    finally:
        worker.stop()

    assert get_job(conn, interrupted_id).state == "done"
    assert get_job(conn, woken_id).state == "done"


def test_unserializable_result_fails_job_as_internal_error(conn, tmp_path):
    job_id = enqueue(conn)

    make_worker(tmp_path, lambda _conn, _job: {"bad": object()}).run_pending()

    job = get_job(conn, job_id)
    assert (job.state, job.error["code"]) == ("failed", "internal_error")


def test_loop_survives_a_failing_iteration(conn, tmp_path, monkeypatch):
    real_claim = worker_module.claim_next_job
    calls = []

    def flaky_claim(claim_conn):
        calls.append(1)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        return real_claim(claim_conn)

    monkeypatch.setattr(worker_module, "claim_next_job", flaky_claim)
    monkeypatch.setattr(worker_module, "_ERROR_BACKOFF_SECONDS", 0.05)
    job_id = enqueue(conn)
    worker = make_worker(tmp_path, lambda _conn, _job: {"ok": True}, poll_seconds=0.05)
    worker.start()
    try:
        deadline = time.monotonic() + 2
        while get_job(conn, job_id).state != "done" and time.monotonic() < deadline:
            time.sleep(0.01)
    finally:
        worker.stop()

    assert get_job(conn, job_id).result == {"ok": True}


def test_second_start_raises_while_loop_is_alive(tmp_path):
    worker = make_worker(tmp_path, lambda _conn, _job: {}, poll_seconds=0.05)
    worker.start()
    try:
        with pytest.raises(RuntimeError):
            worker.start()
    finally:
        worker.stop()
