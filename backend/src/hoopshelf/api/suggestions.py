import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Request

from hoopshelf.ai.job import ai_config_from
from hoopshelf.ai.suggestions import (
    InvalidSuggestion,
    PatternBusy,
    SuggestionNotFound,
    dismiss_pending_tags,
    set_category_state,
    set_tag_state,
    set_title_state,
)
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.patterns import existing_pattern
from hoopshelf.api.presenters import present_job, present_pattern_detail
from hoopshelf.api.schemas import JobOut, PatternDetail, SuggestionUpdate, TagSuggestionsDismissal
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import AI_STEP, Job, create_job, list_active_jobs_of_pattern
from hoopshelf.db.patterns import get_pattern
from hoopshelf.ingest.library import FolderNameTaken, rename_pattern_folder
from hoopshelf.paths import Paths
from hoopshelf.settings.store import load_settings

AI_JOB_KIND = "ai_suggest"

router = APIRouter(prefix="/api/patterns/{pattern_id}/suggestions")


@router.post("", operation_id="ask_for_suggestions", status_code=202, response_model=JobOut)
def ask_for_suggestions(
    pattern_id: int, request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)]
) -> JobOut:
    """Queues a job that asks the AI service again.

    A job of the pattern that will still ask, an ingest included, is returned instead. The
    worker runs one job at a time, so a new job waits for any other job of the pattern.
    """
    with transaction(conn):
        existing_pattern(conn, pattern_id)
        if ai_config_from(load_settings(conn)) is None:
            raise ApiError(409, "ai_not_configured")
        job = _active_suggestion_job(conn, pattern_id) or create_job(
            conn,
            job_id=uuid4().hex,
            kind=AI_JOB_KIND,
            step_keys=(AI_STEP,),
            pattern_id=pattern_id,
        )
    request.app.state.worker.wake()
    return present_job(job)


def _active_suggestion_job(conn: sqlite3.Connection, pattern_id: int) -> Job | None:
    return next(
        (job for job in list_active_jobs_of_pattern(conn, pattern_id) if _will_ask(job)),
        None,
    )


def _will_ask(job: Job) -> bool:
    return any(step.key == AI_STEP and step.state in ("pending", "active") for step in job.steps)


@router.put("/title", operation_id="set_title_suggestion_state", response_model=PatternDetail)
def put_title_suggestion(
    pattern_id: int,
    body: SuggestionUpdate,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    paths: Paths = request.app.state.paths
    renamed: tuple[str, str] | None = None
    try:
        with _suggestion_errors(), transaction(conn):
            old_folder_name = existing_pattern(conn, pattern_id)["folder_name"]
            set_title_state(conn, paths, pattern_id, body.state)
            new_folder_name = get_pattern(conn, pattern_id)["folder_name"]
            if new_folder_name != old_folder_name:
                renamed = old_folder_name, new_folder_name
    except BaseException:
        if renamed is not None:
            old_folder_name, new_folder_name = renamed
            rename_pattern_folder(paths, new_folder_name, old_folder_name)
        raise
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.put("/category", operation_id="set_category_suggestion_state", response_model=PatternDetail)
def put_category_suggestion(
    pattern_id: int,
    body: SuggestionUpdate,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    with _suggestion_errors(), transaction(conn):
        existing_pattern(conn, pattern_id)
        set_category_state(conn, pattern_id, body.state)
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.put("/tags", operation_id="dismiss_tag_suggestions", response_model=PatternDetail)
def put_tag_suggestions(
    pattern_id: int,
    body: TagSuggestionsDismissal,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    with _suggestion_errors(), transaction(conn):
        existing_pattern(conn, pattern_id)
        dismiss_pending_tags(conn, pattern_id)
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@router.put(
    "/tags/{tag:path}", operation_id="set_tag_suggestion_state", response_model=PatternDetail
)
def put_tag_suggestion(
    pattern_id: int,
    tag: str,
    body: SuggestionUpdate,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    with _suggestion_errors(), transaction(conn):
        existing_pattern(conn, pattern_id)
        set_tag_state(conn, pattern_id, tag, body.state)
    return present_pattern_detail(conn, pattern_id, load_settings(conn))


@contextmanager
def _suggestion_errors() -> Iterator[None]:
    try:
        yield
    except SuggestionNotFound:
        raise ApiError(404, "suggestion_not_found") from None
    except PatternBusy:
        raise ApiError(409, "pattern_busy") from None
    except FolderNameTaken as taken:
        raise ApiError(409, "folder_exists", {"folder_name": taken.folder_name}) from None
    except InvalidSuggestion as invalid:
        raise ApiError(
            422,
            "invalid_request",
            {"fields": [{"location": ["suggestion", invalid.field], "type": invalid.error_type}]},
        ) from None
