import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.presenters import present_pattern_detail
from hoopshelf.api.schemas import DesignUpdate, PatternDetail
from hoopshelf.db.connection import transaction
from hoopshelf.ingest.corrections import (
    CorrectionRejected,
    DesignNameTaken,
    DesignNotFound,
    DesignNotInPattern,
    FileNotFound,
    FileNotMovable,
    PatternBusy,
    ensure_pattern_idle,
    pattern_of_design,
    rename_design,
    set_design_comment,
)
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/designs")

_STATUS_OF_REJECTION: dict[type[CorrectionRejected], int] = {
    FileNotFound: 404,
    DesignNotFound: 404,
    PatternBusy: 409,
    DesignNameTaken: 409,
    FileNotMovable: 422,
    DesignNotInPattern: 422,
}


@contextmanager
def rejections_as_api_errors() -> Iterator[None]:
    try:
        yield
    except CorrectionRejected as rejection:
        raise ApiError(_STATUS_OF_REJECTION[type(rejection)], rejection.code) from None


@router.patch("/{design_id}", operation_id="update_design", response_model=PatternDetail)
def patch_design(
    design_id: int,
    body: DesignUpdate,
    request: Request,
    conn: Annotated[sqlite3.Connection, Depends(get_db)],
) -> PatternDetail:
    changes = body.model_dump(exclude_unset=True)
    with rejections_as_api_errors(), transaction(conn):
        pattern_id = pattern_of_design(conn, design_id)
        ensure_pattern_idle(conn, request.app.state.paths, pattern_id)
        if "name" in changes:
            rename_design(conn, design_id, changes["name"])
        if "comment" in changes:
            set_design_comment(conn, design_id, changes["comment"])
    return present_pattern_detail(conn, pattern_id, load_settings(conn))
