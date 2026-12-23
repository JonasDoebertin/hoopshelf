"""A restart while the AI service is asked keeps what she did meanwhile and asks no more often."""

import threading

import pytest

from hoopshelf.ai import job as ai_job
from hoopshelf.ai.job import make_ai_handler
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import (
    MAX_JOB_ATTEMPTS,
    claim_next_job,
    finish_job,
    get_job,
    is_pattern_busy,
    requeue_interrupted,
)
from hoopshelf.ingest import pipeline
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.pipeline import make_ingest_handler
from tests.ai.fake_service import DEFAULT_SUGGESTION
from tests.builders.scenarios import SCENARIOS


class SimulatedCrash(BaseException):
    """Ends the handler the way a killed process would: nothing records the failure."""


@pytest.fixture
def upload(client, tmp_path, ai_service, enable_ai):
    enable_ai(ai_service.url)
    zip_path = SCENARIOS["autumn_leaves"](tmp_path / "autumn_leaves.zip")
    response = client.post(
        "/api/uploads", params={"filename": zip_path.name}, content=zip_path.read_bytes()
    )
    assert response.status_code == 202, response.json()
    return response.json()["job"]["id"]


def stop_after(conn, paths, monkeypatch, target, name: str) -> None:
    """Claim the next job and stop the process right after `target.name` has run."""
    run = getattr(target, name)

    def run_then_stop(*args, **kwargs):
        run(*args, **kwargs)
        raise SimulatedCrash

    with monkeypatch.context() as patch:
        patch.setattr(target, name, run_then_stop)
        with transaction(conn):
            claimed = claim_next_job(conn)
        with pytest.raises(SimulatedCrash):
            handler_of(paths, claimed.kind)(conn, claimed)


def handler_of(paths, kind: str):
    if kind == "ingest":
        return make_ingest_handler(paths, IngestLimits())
    return make_ai_handler(paths)


def run_the_upload(conn, paths) -> None:
    """Run the upload until it has queued its request to the AI service."""
    with transaction(conn):
        claimed = claim_next_job(conn)
    result = handler_of(paths, claimed.kind)(conn, claimed)
    with transaction(conn):
        finish_job(conn, claimed.id, result)


def stop_while_the_service_answers(conn, paths, monkeypatch) -> None:
    stop_after(conn, paths, monkeypatch, ai_job, "request_suggestions")


def suggestion_job_ids(conn, pattern_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT id FROM jobs WHERE kind = 'ai_suggest' AND pattern_id = ?", (pattern_id,)
    )
    return [row["id"] for row in rows]


def requeue(conn) -> None:
    with transaction(conn):
        requeue_interrupted(conn)


def detail_of(client, pattern_id: int) -> dict:
    return client.get(f"/api/patterns/{pattern_id}").json()


def cover_id(detail: dict) -> int:
    return next(image["id"] for image in detail["images"] if image["is_cover"])


def test_a_restart_while_the_service_answers_keeps_her_edits_and_asks_once_more(
    client, conn_for_client, paths, monkeypatch, ai_service, upload
):
    conn = conn_for_client
    run_the_upload(conn, paths)
    stop_while_the_service_answers(conn, paths, monkeypatch)
    pattern_id = get_job(conn, upload).pattern_id
    before = detail_of(client, pattern_id)
    stitch = next(image for image in before["images"] if image["kind"] == "stitch")
    assert cover_id(before) != stitch["id"]
    for change in ({"cover_image_id": stitch["id"]}, {"status": "saved"}):
        response = client.patch(f"/api/patterns/{pattern_id}", json=change)
        assert response.status_code == 200, response.json()

    requeue(conn)
    assert not is_pattern_busy(conn, pattern_id)
    ai_service.hold()
    worker = threading.Thread(target=client.app.state.worker.run_pending)
    worker.start()
    try:
        assert ai_service.received.wait(10), "the AI service was not asked again"
        assert not is_pattern_busy(conn, pattern_id)
        renamed = client.patch(f"/api/patterns/{pattern_id}", json={"title": "Autumn leaves"})
        assert renamed.status_code == 200, renamed.json()
    finally:
        ai_service.release()
        worker.join(30)

    [asking] = suggestion_job_ids(conn, pattern_id)
    assert client.get(f"/api/uploads/{asking}").json()["state"] == "done"
    after = detail_of(client, pattern_id)
    assert [image["id"] for image in after["images"]] == [image["id"] for image in before["images"]]
    assert cover_id(after) == stitch["id"]
    assert after["status"] == "saved"
    assert after["title"] == "Autumn leaves"
    assert after["ai"]["status"] == "ready"
    assert len(ai_service.requests) == 2


def test_a_restart_after_the_suggestions_were_stored_asks_no_more(
    client, conn_for_client, paths, monkeypatch, ai_service, upload
):
    conn = conn_for_client
    run_the_upload(conn, paths)
    stop_after(conn, paths, monkeypatch, ai_job, "run_suggestion_step")
    pattern_id = get_job(conn, upload).pattern_id
    accepted = client.put(
        f"/api/patterns/{pattern_id}/suggestions/title", json={"state": "accepted"}
    )
    assert accepted.status_code == 200, accepted.json()

    requeue(conn)
    client.app.state.worker.run_pending()

    [asking] = suggestion_job_ids(conn, pattern_id)
    job = client.get(f"/api/uploads/{asking}").json()
    assert job["state"] == "done"
    assert job["steps"] == [{"key": "ai_suggestions", "state": "done", "detail": {}}]
    detail = detail_of(client, pattern_id)
    assert detail["title"] == DEFAULT_SUGGESTION["title"]
    assert detail["ai"]["title"]["state"] == "accepted"
    assert len(ai_service.requests) == 1


def test_an_upload_asks_the_service_at_most_once_per_attempt_across_restarts(
    client, conn_for_client, paths, monkeypatch, ai_service, upload
):
    conn = conn_for_client
    run_the_upload(conn, paths)
    for _ in range(MAX_JOB_ATTEMPTS):
        stop_while_the_service_answers(conn, paths, monkeypatch)
        requeue(conn)

    pattern_id = get_job(conn, upload).pattern_id
    [asking] = suggestion_job_ids(conn, pattern_id)
    assert get_job(conn, asking).state == "failed"
    assert get_job(conn, upload).state == "done"
    assert len(ai_service.requests) == MAX_JOB_ATTEMPTS
    assert len(detail_of(client, pattern_id)["images"]) == 7


def test_a_restart_after_the_upload_queued_its_request_queues_no_second_one(
    client, conn_for_client, paths, monkeypatch, ai_service, upload
):
    conn = conn_for_client
    stop_after(conn, paths, monkeypatch, pipeline._IngestRun, "_hand_over_suggestions")

    requeue(conn)
    client.app.state.worker.run_pending()

    job = get_job(conn, upload)
    assert job.state == "done"
    assert job.result["design_count"] == 6
    assert len(suggestion_job_ids(conn, job.pattern_id)) == 1
    assert len(ai_service.requests) == 1
