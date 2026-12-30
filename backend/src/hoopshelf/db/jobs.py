import json
import sqlite3
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from uuid import uuid4

STEP_KEYS = (
    "uploading",
    "unpacking",
    "reading_designs",
    "checking_duplicates",
    "drawing_previews",
    "ai_suggestions",
)
AI_STEP = "ai_suggestions"
AI_JOB_KIND = "ai_suggest"
FINISHED_STEP_STATES = frozenset({"done", "skipped", "failed"})
UNFINISHED_STEP_STATES = frozenset({"pending", "active"})
MAX_JOB_ATTEMPTS = 3


@dataclass(frozen=True)
class Step:
    key: str
    state: str
    detail: dict


@dataclass(frozen=True)
class Job:
    id: str
    kind: str
    state: str
    filename: str | None
    size_bytes: int | None
    zip_sha256: str | None
    steps: tuple[Step, ...]
    pattern_id: int | None
    result: dict | None
    error: dict | None
    asked_by_person: bool


class JobAbandoned(Exception):
    """Raised inside a handler when its job is no longer running, so it must stop writing."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _load_json(text: str | None) -> dict | None:
    return None if text is None else json.loads(text)


def _dump_steps(steps: Sequence[Step]) -> str:
    return json.dumps([{"key": s.key, "state": s.state, "detail": s.detail} for s in steps])


def _to_job(row: sqlite3.Row) -> Job:
    steps = tuple(Step(s["key"], s["state"], s["detail"]) for s in json.loads(row["steps"]))
    return Job(
        id=row["id"],
        kind=row["kind"],
        state=row["state"],
        filename=row["filename"],
        size_bytes=row["size_bytes"],
        zip_sha256=row["zip_sha256"],
        steps=steps,
        pattern_id=row["pattern_id"],
        result=_load_json(row["result"]),
        error=_load_json(row["error"]),
        asked_by_person=bool(row["asked_by_person"]),
    )


def create_job(
    conn: sqlite3.Connection,
    *,
    job_id: str,
    kind: str,
    step_keys: Sequence[str],
    done_step_keys: Collection[str] = (),
    filename: str | None = None,
    size_bytes: int | None = None,
    zip_sha256: str | None = None,
    pattern_id: int | None = None,
    asked_by_person: bool = False,
) -> Job:
    unknown_keys = set(done_step_keys) - set(step_keys)
    if unknown_keys:
        raise ValueError(f"Steps marked done are not steps of the job: {sorted(unknown_keys)}")
    steps = [Step(key, "done" if key in done_step_keys else "pending", {}) for key in step_keys]
    conn.execute(
        "INSERT INTO jobs (id, kind, state, filename, size_bytes, zip_sha256, steps,"
        " pattern_id, asked_by_person, created_at) VALUES (?, ?, 'queued', ?, ?, ?, ?, ?, ?, ?)",
        (
            job_id,
            kind,
            filename,
            size_bytes,
            zip_sha256,
            _dump_steps(steps),
            pattern_id,
            asked_by_person,
            _now(),
        ),
    )
    job = get_job(conn, job_id)
    assert job is not None
    return job


def queue_suggestions(
    conn: sqlite3.Connection, pattern_id: int, *, asked_by_person: bool = False
) -> Job:
    """Queue a request to the AI service as a job of its own."""
    return create_job(
        conn,
        job_id=uuid4().hex,
        kind=AI_JOB_KIND,
        step_keys=(AI_STEP,),
        pattern_id=pattern_id,
        asked_by_person=asked_by_person,
    )


def mark_asked_by_person(conn: sqlite3.Connection, job_id: str) -> None:
    """Put a person's request on the job, so it goes before the jobs nobody waits for."""
    conn.execute("UPDATE jobs SET asked_by_person = 1 WHERE id = ?", (job_id,))


def get_job(conn: sqlite3.Connection, job_id: str) -> Job | None:
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return None if row is None else _to_job(row)


def list_active_jobs(conn: sqlite3.Connection) -> list[Job]:
    rows = conn.execute(
        "SELECT * FROM jobs WHERE state IN ('queued', 'running') ORDER BY created_at, rowid"
    ).fetchall()
    return [_to_job(row) for row in rows]


def list_active_jobs_of_pattern(conn: sqlite3.Connection, pattern_id: int) -> list[Job]:
    rows = conn.execute(
        "SELECT * FROM jobs WHERE pattern_id = ? AND state IN ('queued', 'running')",
        (pattern_id,),
    ).fetchall()
    return [_to_job(row) for row in rows]


def is_pattern_busy(conn: sqlite3.Connection, pattern_id: int) -> bool:
    """Whether a job still works on the files, designs or previews of the pattern.

    Waiting for AI suggestions does not count: that step only reads, and its answer is
    compared with the values current when it is stored. A queued ingest counts while a step
    other than that one is unfinished, because a resumed run draws the previews again
    unless it had finished them.
    """
    return any(_holds_pattern(job) for job in list_active_jobs_of_pattern(conn, pattern_id))


def _holds_pattern(job: Job) -> bool:
    if job.kind == AI_JOB_KIND:
        return False
    return any(step.state not in FINISHED_STEP_STATES for step in job.steps if step.key != AI_STEP)


def will_ask_for_suggestions(job: Job) -> bool:
    """Whether the job still has to ask the AI service, or is asking it now."""
    return any(step.key == AI_STEP and step.state in UNFINISHED_STEP_STATES for step in job.steps)


def find_active_job_by_zip(conn: sqlite3.Connection, zip_sha256: str) -> Job | None:
    row = conn.execute(
        "SELECT * FROM jobs WHERE zip_sha256 = ? AND state IN ('queued', 'running')"
        " ORDER BY created_at, rowid LIMIT 1",
        (zip_sha256,),
    ).fetchone()
    return None if row is None else _to_job(row)


def _with_step_state(
    steps: tuple[Step, ...], key: str, state: str, detail: dict | None
) -> tuple[Step, ...]:
    return tuple(
        replace(step, state=state, detail=step.detail if detail is None else detail)
        if step.key == key
        else step
        for step in steps
    )


def claim_next_job(conn: sqlite3.Connection) -> Job | None:
    """Claim the oldest queued job, first those a person asked for, then uploads.

    Requests to the AI service that follow an upload come last, so a slow service delays only
    the suggestions, never the next upload. A person who asks for suggestions waits on the
    review page, so that request goes before the uploads still queued.
    """
    row = conn.execute(
        "SELECT * FROM jobs WHERE state = 'queued'"
        " ORDER BY asked_by_person DESC, kind = ?, created_at, rowid LIMIT 1",
        (AI_JOB_KIND,),
    ).fetchone()
    if row is None:
        return None
    job = _to_job(row)
    first_pending = next((s.key for s in job.steps if s.state == "pending"), None)
    steps = (
        job.steps
        if first_pending is None
        else _with_step_state(job.steps, first_pending, "active", None)
    )
    conn.execute(
        "UPDATE jobs SET state = 'running', attempts = attempts + 1, started_at = ?, steps = ?"
        " WHERE id = ?",
        (_now(), _dump_steps(steps), job.id),
    )
    return replace(job, state="running", steps=steps)


def ensure_running(conn: sqlite3.Connection, job_id: str) -> None:
    row = conn.execute("SELECT state FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None or row["state"] != "running":
        raise JobAbandoned(job_id)


def set_step(
    conn: sqlite3.Connection, job_id: str, key: str, state: str, detail: dict | None = None
) -> None:
    job = get_job(conn, job_id)
    if job is None:
        return
    if key not in {step.key for step in job.steps}:
        raise ValueError(f"Job {job_id} has no step {key!r}")
    if job.state != "running":
        return
    steps = _with_step_state(job.steps, key, state, detail)
    conn.execute(
        "UPDATE jobs SET steps = ? WHERE id = ? AND state = 'running'", (_dump_steps(steps), job_id)
    )


def attach_pattern(conn: sqlite3.Connection, job_id: str, pattern_id: int) -> None:
    conn.execute(
        "UPDATE jobs SET pattern_id = ? WHERE id = ? AND state = 'running'", (pattern_id, job_id)
    )


def store_job_result(conn: sqlite3.Connection, job_id: str, result: dict) -> None:
    """Keep the result of a job that still runs its last step, so it can be shown already."""
    conn.execute(
        "UPDATE jobs SET result = ? WHERE id = ? AND state = 'running'",
        (json.dumps(result), job_id),
    )


def finish_job(conn: sqlite3.Connection, job_id: str, result: dict) -> None:
    conn.execute(
        "UPDATE jobs SET state = 'done', result = ?, finished_at = ? WHERE id = ? AND state = 'running'",
        (json.dumps(result), _now(), job_id),
    )


def fail_job(conn: sqlite3.Connection, job_id: str, code: str, params: dict | None = None) -> None:
    job = get_job(conn, job_id)
    if job is None or job.state not in ("queued", "running"):
        return
    steps = tuple(replace(s, state="failed") if s.state == "active" else s for s in job.steps)
    conn.execute(
        "UPDATE jobs SET state = 'failed', steps = ?, error = ?, finished_at = ?"
        " WHERE id = ? AND state IN ('queued', 'running')",
        (_dump_steps(steps), json.dumps({"code": code, "params": params or {}}), _now(), job_id),
    )


def requeue_interrupted(conn: sqlite3.Connection) -> int:
    """Queue jobs a stopped process left running again; returns how many were queued.

    A job interrupted on its last allowed attempt fails instead, so an upload that takes the
    process down cannot crash it again on every start. The step a job was in starts over,
    and the steps it had finished stay finished. The result it showed early waits for the
    new run.
    """
    rows = conn.execute("SELECT * FROM jobs WHERE state = 'running'").fetchall()
    requeued = 0
    for row in rows:
        job = _to_job(row)
        if row["attempts"] >= MAX_JOB_ATTEMPTS:
            fail_job(conn, job.id, "internal_error")
            continue
        steps = tuple(replace(s, state="pending") if s.state == "active" else s for s in job.steps)
        conn.execute(
            "UPDATE jobs SET state = 'queued', started_at = NULL, result = NULL, steps = ?"
            " WHERE id = ?",
            (_dump_steps(steps), job.id),
        )
        requeued += 1
    return requeued


def delete_finished_before(
    conn: sqlite3.Connection, cutoff_iso: str, *, staged_job_ids: Collection[str] = ()
) -> int:
    """Delete jobs that finished before the cutoff.

    A job whose pattern still waits for its staged upload stays: reconcile only moves the
    staging into the pattern folder while the job row exists.
    """
    rows = conn.execute(
        "SELECT id, pattern_id IN (SELECT id FROM patterns) AS has_pattern FROM jobs"
        " WHERE state IN ('done', 'failed') AND finished_at < ?",
        (cutoff_iso,),
    ).fetchall()
    expired = [
        row["id"] for row in rows if not (row["has_pattern"] and row["id"] in staged_job_ids)
    ]
    conn.executemany("DELETE FROM jobs WHERE id = ?", [(job_id,) for job_id in expired])
    return len(expired)
