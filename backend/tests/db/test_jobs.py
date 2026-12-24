from uuid import uuid4

import pytest

from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import (
    MAX_JOB_ATTEMPTS,
    STEP_KEYS,
    JobAbandoned,
    attach_pattern,
    claim_next_job,
    create_job,
    delete_finished_before,
    ensure_running,
    fail_job,
    find_active_job_by_zip,
    finish_job,
    get_job,
    is_pattern_busy,
    list_active_jobs,
    mark_asked_by_person,
    requeue_interrupted,
    set_step,
    store_job_result,
)
from tests.builders.rows import add_pattern


def make_job(conn, **kwargs):
    with transaction(conn):
        return create_job(
            conn, job_id=uuid4().hex, kind="ingest", step_keys=STEP_KEYS[:3], **kwargs
        )


def step_states(job):
    return {step.key: step.state for step in job.steps}


def test_create_job_starts_queued_with_pending_steps(conn):
    job = make_job(conn, filename="rose.zip", size_bytes=10, zip_sha256="abc")

    assert job.state == "queued"
    assert step_states(job) == {
        "uploading": "pending",
        "unpacking": "pending",
        "reading_designs": "pending",
    }
    assert (job.filename, job.size_bytes, job.zip_sha256) == ("rose.zip", 10, "abc")


def test_steps_already_finished_by_the_caller_start_done(conn):
    job = make_job(conn, done_step_keys=("uploading",))

    with transaction(conn):
        claimed = claim_next_job(conn)

    assert step_states(job)["uploading"] == "done"
    assert step_states(claimed) == {
        "uploading": "done",
        "unpacking": "active",
        "reading_designs": "pending",
    }


def test_steps_marked_done_must_be_steps_of_the_job(conn):
    with pytest.raises(ValueError, match="ai_suggestions"):
        make_job(conn, done_step_keys=("ai_suggestions",))


def test_jobs_are_claimed_oldest_first_and_never_twice(conn):
    first, second = make_job(conn), make_job(conn)

    with transaction(conn):
        claimed_first = claim_next_job(conn)
        claimed_second = claim_next_job(conn)
        claimed_third = claim_next_job(conn)

    assert (claimed_first.id, claimed_second.id, claimed_third) == (first.id, second.id, None)
    assert claimed_first.state == "running"
    assert step_states(claimed_first)["uploading"] == "active"
    assert get_job(conn, first.id).state == "running"


def make_ai_job(conn, **kwargs):
    with transaction(conn):
        return create_job(
            conn, job_id=uuid4().hex, kind="ai_suggest", step_keys=("ai_suggestions",), **kwargs
        )


def claim_all(conn):
    with transaction(conn):
        return [job.id for job in iter(lambda: claim_next_job(conn), None)]


def test_uploads_are_claimed_before_requests_to_the_ai_service(conn):
    asking = make_ai_job(conn)
    upload = make_job(conn)

    assert claim_all(conn) == [upload.id, asking.id]


def test_a_request_a_person_asked_for_is_claimed_before_queued_uploads(conn):
    automatic = make_ai_job(conn)
    uploads = [make_job(conn), make_job(conn)]
    asked = [make_ai_job(conn, asked_by_person=True), make_ai_job(conn, asked_by_person=True)]

    assert claim_all(conn) == [job.id for job in (*asked, *uploads, automatic)]


def test_a_queued_request_moves_to_the_front_once_a_person_asks_for_it(conn):
    other, waiting = make_ai_job(conn), make_ai_job(conn)
    upload = make_job(conn)

    with transaction(conn):
        mark_asked_by_person(conn, waiting.id)

    assert claim_all(conn) == [waiting.id, upload.id, other.id]


def test_a_request_a_person_asked_for_stays_first_after_a_restart(conn):
    upload = make_job(conn)
    asked = make_ai_job(conn, asked_by_person=True)
    with transaction(conn):
        claim_next_job(conn)
        requeue_interrupted(conn)

    assert claim_all(conn) == [asked.id, upload.id]


def test_set_step_changes_only_that_step(conn):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        set_step(conn, job.id, "unpacking", "done", {"file_count": 27})

    steps = {step.key: step for step in get_job(conn, job.id).steps}
    assert steps["unpacking"].state == "done"
    assert steps["unpacking"].detail == {"file_count": 27}
    assert steps["uploading"].state == "active"
    assert steps["reading_designs"].state == "pending"


def test_writes_are_ignored_unless_job_is_running(conn):
    job = make_job(conn)
    with transaction(conn):
        set_step(conn, job.id, "unpacking", "done")
        finish_job(conn, job.id, {"pattern_id": 1})

    assert get_job(conn, job.id).state == "queued"
    with pytest.raises(JobAbandoned):
        ensure_running(conn, job.id)


def test_finish_job_stores_result(conn):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        finish_job(conn, job.id, {"pattern_id": 7})

    finished = get_job(conn, job.id)
    assert (finished.state, finished.result) == ("done", {"pattern_id": 7})


def test_a_running_job_shows_its_result_before_it_finishes(conn):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        store_job_result(conn, job.id, {"pattern_id": 7})

    running = get_job(conn, job.id)
    assert (running.state, running.result) == ("running", {"pattern_id": 7})


def test_a_result_is_not_stored_for_a_job_that_does_not_run(conn):
    job = make_job(conn)
    with transaction(conn):
        store_job_result(conn, job.id, {"pattern_id": 7})

    assert get_job(conn, job.id).result is None


def test_a_requeued_job_drops_the_result_it_showed_while_running(conn):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        store_job_result(conn, job.id, {"pattern_id": 7})
        requeue_interrupted(conn)

    assert get_job(conn, job.id).result is None


def test_fail_job_marks_active_step_failed_and_ignores_later_calls(conn):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        fail_job(conn, job.id, "damaged_zip", {"name": "a"})
        fail_job(conn, job.id, "timed_out")

    failed = get_job(conn, job.id)
    assert failed.state == "failed"
    assert failed.error == {"code": "damaged_zip", "params": {"name": "a"}}
    assert step_states(failed)["uploading"] == "failed"


def test_requeue_interrupted_resets_running_jobs(conn):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        assert requeue_interrupted(conn) == 1

    requeued = get_job(conn, job.id)
    assert requeued.state == "queued"
    assert step_states(requeued)["uploading"] == "pending"


def interrupt(conn, job_id):
    """Leave the job running as a process that died in the middle of it would."""
    with transaction(conn):
        claimed = claim_next_job(conn)
    assert claimed.id == job_id
    with transaction(conn):
        return requeue_interrupted(conn)


def test_a_job_interrupted_on_its_last_attempt_fails_instead_of_running_again(conn):
    job = make_job(conn)
    for _ in range(MAX_JOB_ATTEMPTS - 1):
        assert interrupt(conn, job.id) == 1
        assert get_job(conn, job.id).state == "queued"

    assert interrupt(conn, job.id) == 0

    failed = get_job(conn, job.id)
    assert failed.state == "failed"
    assert failed.error == {"code": "internal_error", "params": {}}
    assert step_states(failed)["uploading"] == "failed"


def test_a_job_interrupted_on_its_last_attempt_keeps_its_pattern(conn):
    job = make_job(conn)
    with transaction(conn):
        pattern_id = add_pattern(conn)
    for _ in range(MAX_JOB_ATTEMPTS - 1):
        interrupt(conn, job.id)
    with transaction(conn):
        claim_next_job(conn)
        attach_pattern(conn, job.id, pattern_id)
        requeue_interrupted(conn)

    failed = get_job(conn, job.id)
    assert failed.state == "failed"
    assert failed.pattern_id == pattern_id


def test_active_job_lookups(conn):
    job = make_job(conn, zip_sha256="same")
    other = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        claim_next_job(conn)
        finish_job(conn, other.id, {})

    assert [j.id for j in list_active_jobs(conn)] == [job.id]
    assert find_active_job_by_zip(conn, "same").id == job.id
    assert find_active_job_by_zip(conn, "other") is None


def test_delete_finished_before_keeps_active_and_recent_jobs(conn):
    finished, active = make_job(conn), make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        finish_job(conn, finished.id, {})

    with transaction(conn):
        assert delete_finished_before(conn, "2000-01-01T00:00:00+00:00") == 0
        assert delete_finished_before(conn, "9999-01-01T00:00:00+00:00") == 1

    assert get_job(conn, finished.id) is None
    assert get_job(conn, active.id) is not None


def finished_job(conn, pattern_id=None):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        if pattern_id is not None:
            attach_pattern(conn, job.id, pattern_id)
        finish_job(conn, job.id, {})
    return job


def test_delete_finished_before_keeps_a_job_whose_pattern_waits_for_its_staging(conn):
    with transaction(conn):
        waiting_pattern, settled_pattern = add_pattern(conn), add_pattern(conn)
    waiting = finished_job(conn, waiting_pattern)
    settled = finished_job(conn, settled_pattern)
    without_pattern = finished_job(conn)

    with transaction(conn):
        deleted = delete_finished_before(
            conn,
            "9999-01-01T00:00:00+00:00",
            staged_job_ids={waiting.id, without_pattern.id},
        )

    assert deleted == 2
    assert get_job(conn, waiting.id) is not None
    assert get_job(conn, settled.id) is None
    assert get_job(conn, without_pattern.id) is None


def test_set_step_rejects_unknown_key(conn):
    job = make_job(conn)
    with transaction(conn):
        claim_next_job(conn)
        with pytest.raises(ValueError):
            set_step(conn, job.id, "nonexistent", "done")


class TestPatternBusy:
    def job_of(self, conn, *, kind="ingest", steps=STEP_KEYS, done=(), claim=True):
        with transaction(conn):
            pattern_id = add_pattern(conn)
            job = create_job(
                conn,
                job_id=uuid4().hex,
                kind=kind,
                step_keys=steps,
                done_step_keys=done,
                pattern_id=pattern_id,
            )
            if claim:
                claim_next_job(conn)
        return pattern_id, job

    def test_an_idle_pattern_is_not_busy(self, conn):
        with transaction(conn):
            pattern_id = add_pattern(conn)

        assert not is_pattern_busy(conn, pattern_id)

    def test_an_ingest_that_still_draws_previews_is_busy(self, conn):
        pattern_id, _ = self.job_of(conn, done=STEP_KEYS[:4])

        assert is_pattern_busy(conn, pattern_id)

    def test_an_ingest_waiting_only_for_suggestions_is_not_busy(self, conn):
        pattern_id, _ = self.job_of(conn, done=STEP_KEYS[:5])

        assert not is_pattern_busy(conn, pattern_id)

    def test_a_queued_ingest_that_still_draws_previews_is_busy(self, conn):
        pattern_id, _ = self.job_of(conn, done=STEP_KEYS[:4], claim=False)

        assert is_pattern_busy(conn, pattern_id)

    def test_a_queued_ingest_with_its_previews_drawn_is_not_busy(self, conn):
        pattern_id, _ = self.job_of(conn, done=STEP_KEYS[:5], claim=False)

        assert not is_pattern_busy(conn, pattern_id)

    def test_asking_for_suggestions_is_not_busy(self, conn):
        pattern_id, _ = self.job_of(conn, kind="ai_suggest", steps=("ai_suggestions",))

        assert not is_pattern_busy(conn, pattern_id)

    def test_a_finished_ingest_is_not_busy(self, conn):
        pattern_id, job = self.job_of(conn, done=STEP_KEYS[:5])
        with transaction(conn):
            finish_job(conn, job.id, {})

        assert not is_pattern_busy(conn, pattern_id)


def requeued_ingest_with_pattern(conn, done_step_keys):
    """Claim, interrupt and claim again an ingest whose pattern exists."""
    with transaction(conn):
        pattern_id = add_pattern(conn)
        job = create_job(
            conn,
            job_id=uuid4().hex,
            kind="ingest",
            step_keys=STEP_KEYS,
            done_step_keys=done_step_keys,
            pattern_id=pattern_id,
        )
        claim_next_job(conn)
        requeue_interrupted(conn)
    assert get_job(conn, job.id).state == "queued"
    with transaction(conn):
        claimed = claim_next_job(conn)
    assert claimed.id == job.id
    return pattern_id, claimed


def test_a_requeued_ingest_draws_unfinished_previews_again(conn):
    pattern_id, claimed = requeued_ingest_with_pattern(conn, STEP_KEYS[:4])

    assert step_states(claimed)["drawing_previews"] == "active"
    assert is_pattern_busy(conn, pattern_id)


def test_a_requeued_ingest_keeps_the_previews_it_had_drawn(conn):
    pattern_id, claimed = requeued_ingest_with_pattern(conn, STEP_KEYS[:5])

    assert step_states(claimed)["drawing_previews"] == "done"
    assert step_states(claimed)["ai_suggestions"] == "active"
    assert not is_pattern_busy(conn, pattern_id)


def test_a_requeued_ingest_keeps_a_finished_ai_step(conn):
    _, claimed = requeued_ingest_with_pattern(conn, STEP_KEYS)

    assert set(step_states(claimed).values()) == {"done"}
