import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from hoopshelf.api.corrections import rejections_as_api_errors
from hoopshelf.api.deps import get_db
from hoopshelf.api.presenters import present_pattern_detail
from hoopshelf.api.schemas import DesignUpdate, PatternDetail
from hoopshelf.db.connection import transaction
from hoopshelf.ingest.corrections import (
    ensure_pattern_idle,
    pattern_of_design,
    rename_design,
    set_design_comment,
)
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api/designs")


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
