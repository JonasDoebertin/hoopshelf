import dataclasses
import hashlib
import logging
import os
import sqlite3
import stat
import threading
import time
import zipfile
from datetime import UTC, datetime, timedelta
from typing import get_args
from uuid import uuid4

import anyio
import pytest
from fastapi.testclient import TestClient

from hoopshelf import disk
from hoopshelf.api import uploads
from hoopshelf.api.schemas import StepKey
from hoopshelf.api.uploads import _ReceivedUpload, _register_upload, upload_filename
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import STEP_KEYS, claim_next_job, create_job, finish_job, get_job
from hoopshelf.db.migrate import migrate
from hoopshelf.main import create_app
from tests.builders.rows import add_pattern
from tests.builders.scenarios import SCENARIOS
from tests.builders.zips import ZipBuilder

INGEST_STEP_KEYS = [key for key in STEP_KEYS if key != "ai_suggestions"]
ONE_MB = 1024 * 1024
REQUEST_HEADERS = {"X-Hoopshelf-Request": "1"}


@pytest.fixture
def scenario_zip(tmp_path):
    def build(scenario: str) -> bytes:
        (tmp_path / "zips").mkdir(exist_ok=True)
        return SCENARIOS[scenario](tmp_path / "zips" / f"{scenario}.zip").read_bytes()

    return build


@pytest.fixture
def small_limit_client(config):
    app = create_app(dataclasses.replace(config, max_upload_bytes=ONE_MB), start_worker=False)
    with TestClient(app, headers=REQUEST_HEADERS) as test_client:
        yield test_client


def upload(client, data, filename="autumn_leaves.zip"):
    return client.post("/api/uploads", params={"filename": filename}, content=data)


def run_pending(client):
    client.app.state.worker.run_pending()


def job_count(conn):
    return conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]


def assert_nothing_staged(paths):
    assert list(paths.incoming_dir.iterdir()) == []


def assert_error(response, status_code, code, params=None):
    assert response.status_code == status_code
    assert response.json() == {"error": {"code": code, "params": params or {}}}


def test_accepted_upload_becomes_a_pattern(client, scenario_zip):
    response = upload(client, scenario_zip("autumn_leaves"))

    assert response.status_code == 202
    body = response.json()
    assert body["outcome"] == "accepted"
    job = body["job"]
    assert [step["key"] for step in job["steps"]] == INGEST_STEP_KEYS
    assert {step["key"]: step["state"] for step in job["steps"]}["uploading"] == "done"
    assert job["state"] == "queued"
    assert job["filename"] == "autumn_leaves.zip"

    run_pending(client)

    finished = client.get(f"/api/uploads/{job['id']}").json()
    assert finished["state"] == "done"
    assert finished["pattern_id"] is not None
    assert finished["result"]["design_count"] == 6
    assert finished["error"] is None


def test_staged_zip_reaches_the_disk_before_its_job_exists(
    client, scenario_zip, conn_for_client, paths, monkeypatch
):
    data = scenario_zip("autumn_leaves")
    flushed = []
    fsync = os.fsync

    def record_fsync(descriptor):
        fsync(descriptor)
        status = os.fstat(descriptor)
        if stat.S_ISDIR(status.st_mode):
            flushed.append(("folder", job_count(conn_for_client)))
        else:
            flushed.append((status.st_size, job_count(conn_for_client)))

    monkeypatch.setattr(disk.os, "fsync", record_fsync)

    assert upload(client, data).status_code == 202

    assert flushed == [(len(data), 0), ("folder", 0)]
    assert job_count(conn_for_client) == 1


def test_same_zip_again(client, scenario_zip, conn_for_client, paths):
    data = scenario_zip("autumn_leaves")
    upload(client, data)
    run_pending(client)
    [pattern] = client.get("/api/patterns").json()["items"]

    response = upload(client, data, filename="again.zip")

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "duplicate_zip"
    assert [existing["id"] for existing in body["existing"]] == [pattern["id"]]
    assert body["uploaded_at"][:10] == pattern["created_at"][:10]
    assert job_count(conn_for_client) == 1
    assert_nothing_staged(paths)
    library_folders = [entry for entry in paths.library_dir.iterdir() if entry.name != ".hoopshelf"]
    assert len(library_folders) == 1


def test_same_zip_while_the_first_is_queued(client, scenario_zip, conn_for_client, paths):
    data = scenario_zip("fox")

    first = upload(client, data)
    second = upload(client, data)

    assert first.status_code == second.status_code == 202
    assert first.json()["job"]["id"] == second.json()["job"]["id"]
    assert job_count(conn_for_client) == 1
    assert [entry.name for entry in paths.incoming_dir.iterdir()] == [
        f"{first.json()['job']['id']}.zip"
    ]


def test_wrong_extension(client, scenario_zip, paths):
    response = upload(client, scenario_zip("fox"), filename="fox.rar")

    assert_error(response, 400, "not_a_zip")
    assert_nothing_staged(paths)


def test_text_file_named_zip(client, paths, conn_for_client):
    response = upload(client, b"just some text", filename="notes.zip")

    assert_error(response, 400, "not_a_zip")
    assert_nothing_staged(paths)
    assert job_count(conn_for_client) == 0


def test_empty_body(client, paths, conn_for_client):
    response = upload(client, b"", filename="empty.zip")

    assert_error(response, 400, "empty_upload")
    assert_nothing_staged(paths)
    assert job_count(conn_for_client) == 0


def test_extension_is_checked_without_regard_to_case(client, scenario_zip):
    response = upload(client, scenario_zip("fox"), filename="FOX.ZIP")

    assert response.status_code == 202
    assert response.json()["job"]["filename"] == "FOX.ZIP"


class BrokenBody(Exception):
    pass


def test_declared_size_above_the_limit(small_limit_client, paths):
    def body_that_must_not_be_read():
        raise BrokenBody
        yield b""

    response = small_limit_client.post(
        "/api/uploads",
        params={"filename": "big.zip"},
        headers={"Content-Length": str(ONE_MB + 1)},
        content=body_that_must_not_be_read(),
    )

    assert_error(response, 413, "upload_too_large", {"max_mb": 1})
    assert_nothing_staged(paths)


def test_streamed_size_above_the_limit(small_limit_client, paths, conn_for_client):
    def chunks():
        for _ in range(3):
            yield b"x" * (ONE_MB // 2)

    response = upload(small_limit_client, chunks())

    assert_error(response, 413, "upload_too_large", {"max_mb": 1})
    assert_nothing_staged(paths)
    assert job_count(conn_for_client) == 0


def zip_of_exactly(size):
    def archive(content_size):
        return ZipBuilder().add("a.pes", b"x" * content_size, zipfile.ZIP_STORED).to_bytes()

    overhead = len(archive(0))
    return archive(size - overhead)


def test_streamed_size_at_the_limit_is_accepted(small_limit_client):
    data = zip_of_exactly(ONE_MB)

    def chunks():
        yield data

    response = upload(small_limit_client, chunks())

    assert response.status_code == 202
    assert response.json()["job"]["size_bytes"] == ONE_MB


def test_broken_upload_leaves_nothing(client, scenario_zip, paths, conn_for_client):
    data = scenario_zip("fox")

    def chunks():
        yield data[:100]
        raise BrokenBody

    with pytest.raises(BrokenBody):
        upload(client, chunks())

    assert_nothing_staged(paths)
    assert job_count(conn_for_client) == 0


def call_upload_directly(app, messages, *, headers=(), before_each_receive=lambda: None):
    """Call the upload route through ASGI, so the test controls every message of the body."""
    sent = []
    pending = iter(messages)

    async def receive():
        before_each_receive()
        return next(pending)

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/uploads",
        "raw_path": b"/api/uploads",
        "root_path": "",
        "query_string": b"filename=fox.zip",
        "headers": [(b"x-hoopshelf-request", b"1"), *headers],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "state": {},
    }
    anyio.run(app, scope, receive, send)
    return sent[0]["status"]


def test_client_that_disconnects_mid_upload_leaves_nothing(client, paths, conn_for_client, caplog):
    caplog.set_level(logging.INFO)
    part_files_seen_mid_upload = set()

    status = call_upload_directly(
        client.app,
        [
            {"type": "http.request", "body": b"PK\x03\x04 first chunk", "more_body": True},
            {"type": "http.disconnect"},
        ],
        headers=[(b"transfer-encoding", b"chunked")],
        before_each_receive=lambda: part_files_seen_mid_upload.update(
            paths.incoming_dir.glob("*.zip.part")
        ),
    )

    assert status == 400
    assert [record for record in caplog.records if record.levelno >= logging.ERROR] == []
    assert "cancelled by the client" in caplog.text
    assert len(part_files_seen_mid_upload) == 1
    assert_nothing_staged(paths)
    assert job_count(conn_for_client) == 0


def test_content_length_that_is_not_a_plain_number_is_ignored(client):
    data = ZipBuilder().add("a.pes", b"x").to_bytes()

    status = call_upload_directly(
        client.app,
        [{"type": "http.request", "body": data, "more_body": False}],
        headers=[(b"content-length", "²".encode("latin-1"))],
    )

    assert status == 202


class SleepingWorker:
    def wake(self):
        pass


@pytest.fixture
def library_conn(paths):
    connection = connect(paths.db_file)
    migrate(connection)
    yield connection
    connection.close()


def test_concurrent_uploads_of_the_same_zip_create_one_job(paths, library_conn):
    conn = library_conn
    data = ZipBuilder().add("a.pes", b"x").to_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    barrier = threading.Barrier(2, timeout=10)
    answers = []

    def register():
        job_id = uuid4().hex
        part = paths.incoming_part(job_id)
        part.write_bytes(data)
        upload = _ReceivedUpload(job_id, "a.zip", part, len(data), sha256)
        barrier.wait()
        answers.append(_register_upload(paths, SleepingWorker(), upload))
        part.unlink(missing_ok=True)

    for _ in range(10):
        answers.clear()
        threads = [threading.Thread(target=register) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert len(answers) == 2
        assert answers[0].job.id == answers[1].job.id
        assert job_count(conn) == 1
        assert [entry.name for entry in paths.incoming_dir.iterdir()] == [
            f"{answers[0].job.id}.zip"
        ]
        with transaction(conn):
            conn.execute("DELETE FROM jobs")
        paths.incoming_zip(answers[0].job.id).unlink()


def test_failed_job_creation_removes_the_staged_zip(
    client, scenario_zip, paths, conn_for_client, monkeypatch
):
    def create_job_that_fails(*args, **kwargs):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(uploads, "create_job", create_job_that_fails)

    with pytest.raises(sqlite3.OperationalError):
        upload(client, scenario_zip("fox"))

    assert_nothing_staged(paths)
    assert job_count(conn_for_client) == 0


def test_failed_job_reports_its_code(client, paths):
    archive = ZipBuilder().add("fine.pes", b"x").add("../evil.txt", b"evil").to_bytes()
    job_id = upload(client, archive, filename="evil.zip").json()["job"]["id"]

    run_pending(client)

    job = client.get(f"/api/uploads/{job_id}").json()
    assert job["state"] == "failed"
    assert job["error"]["code"] == "unsafe_path"
    assert {step["key"]: step["state"] for step in job["steps"]}["unpacking"] == "failed"
    assert job["pattern_id"] is None
    assert_nothing_staged(paths)


def test_unknown_job(client):
    assert_error(client.get("/api/uploads/0123456789abcdef"), 404, "job_not_found")


def test_active_jobs_are_listed(client, scenario_zip):
    job_id = upload(client, scenario_zip("fox")).json()["job"]["id"]

    assert [job["id"] for job in client.get("/api/uploads").json()["jobs"]] == [job_id]

    run_pending(client)

    assert client.get("/api/uploads").json() == {"jobs": []}


def test_upload_needs_the_request_header(bare_client, scenario_zip, paths):
    response = upload(bare_client, scenario_zip("fox"))

    assert_error(response, 403, "missing_request_header")
    assert_nothing_staged(paths)


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("Herbstblätter.zip", "Herbstblätter.zip"),
        ("Herbstbla\u0308tter.zip", "Herbstblätter.zip"),
        ("Rose: <Set>.ZIP", "Rose_ _Set_.ZIP"),
        ("..hidden.zip", "hidden.zip"),
        (" . spaced.zip", "spaced.zip"),
        (".zip", "pattern.zip"),
        ("folder/inner.zip", "pattern.zip"),
        ("con.zip", "_con.zip"),
    ],
)
def test_upload_filename(filename, expected):
    assert upload_filename(filename) == expected


def test_upload_filename_keeps_the_suffix_within_the_byte_limit():
    name = upload_filename("ä" * 300 + ".zip")

    assert name.endswith(".zip")
    assert len(name.encode()) <= 200
    assert name == "ä" * 98 + ".zip"


def test_worker_started_by_the_app_ingests_uploads(config, scenario_zip):
    with TestClient(create_app(config), headers=REQUEST_HEADERS) as client:
        job_id = upload(client, scenario_zip("fox")).json()["job"]["id"]
        deadline = time.monotonic() + 30
        while (job := client.get(f"/api/uploads/{job_id}").json())["state"] in (
            "queued",
            "running",
        ):
            assert time.monotonic() < deadline
            time.sleep(0.05)

    assert job["state"] == "done"


def make_finished_job(conn, *, finished_days_ago, pattern_id=None):
    with transaction(conn):
        job = create_job(conn, job_id=uuid4().hex, kind="ingest", step_keys=INGEST_STEP_KEYS)
        claim_next_job(conn)
        if pattern_id is not None:
            conn.execute(
                "UPDATE jobs SET pattern_id = pattern_zips.pattern_id, zip_sha256 = sha256"
                " FROM pattern_zips WHERE pattern_zips.pattern_id = ? AND jobs.id = ?",
                (pattern_id, job.id),
            )
        finish_job(conn, job.id, {})
        finished_at = datetime.now(UTC) - timedelta(days=finished_days_ago)
        conn.execute(
            "UPDATE jobs SET finished_at = ? WHERE id = ?", (finished_at.isoformat(), job.id)
        )
    return job.id


def test_startup_prunes_old_jobs_but_keeps_those_whose_staging_is_unfinished(config, paths):
    conn = connect(paths.db_file)
    migrate(conn)
    with transaction(conn):
        pattern_id = add_pattern(conn)
    folder_name = conn.execute(
        "SELECT folder_name FROM patterns WHERE id = ?", (pattern_id,)
    ).fetchone()[0]
    old = make_finished_job(conn, finished_days_ago=8)
    recent = make_finished_job(conn, finished_days_ago=6)
    waiting = make_finished_job(conn, finished_days_ago=8, pattern_id=pattern_id)
    paths.incoming_zip(waiting).write_bytes(b"zip")
    blocking = paths.pattern_original_dir(folder_name) / "fox.zip"
    blocking.parent.mkdir(parents=True)
    blocking.write_bytes(b"something else")

    with TestClient(create_app(config, start_worker=False)):
        pass

    assert get_job(conn, old) is None
    assert get_job(conn, recent) is not None
    assert get_job(conn, waiting) is not None
    assert paths.incoming_zip(waiting).read_bytes() == b"zip"
    conn.close()


def test_startup_requeues_interrupted_jobs(config, paths):
    conn = connect(paths.db_file)
    migrate(conn)
    with transaction(conn):
        create_job(conn, job_id="interrupted", kind="ingest", step_keys=INGEST_STEP_KEYS)
        claim_next_job(conn)

    with TestClient(create_app(config, start_worker=False)):
        assert get_job(conn, "interrupted").state == "queued"
    conn.close()


def test_step_keys_of_the_schema_match_the_jobs():
    assert get_args(StepKey) == STEP_KEYS


def test_openapi_describes_both_upload_outcomes(config):
    responses = create_app(config).openapi()["paths"]["/api/uploads"]["post"]["responses"]

    def schema_of(status):
        return responses[status]["content"]["application/json"]["schema"]

    assert schema_of("202") == {"$ref": "#/components/schemas/UploadAccepted"}
    assert schema_of("200") == {"$ref": "#/components/schemas/UploadDuplicate"}
