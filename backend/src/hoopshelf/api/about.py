import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Request

import hoopshelf
from hoopshelf.about import (
    LICENSE,
    MAKER_NAME,
    MAKER_URL,
    REPOSITORY_URL,
    release_notes_url,
)
from hoopshelf.about.updates import UpdateChecker, is_release_version
from hoopshelf.api.deps import get_db
from hoopshelf.api.schemas import AboutOut, UpdateStatusOut
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api")


@router.get("/about", operation_id="get_about", response_model=AboutOut)
def get_about() -> AboutOut:
    version = hoopshelf.__version__
    is_release = is_release_version(version)
    return AboutOut(
        version=version,
        revision=hoopshelf.__revision__,
        is_release=is_release,
        maker_name=MAKER_NAME,
        maker_url=MAKER_URL,
        repository_url=REPOSITORY_URL,
        release_notes_url=release_notes_url(version) if is_release else None,
        license=LICENSE,
        library_count=0,
    )


@router.get("/about/update", operation_id="get_update_status", response_model=UpdateStatusOut)
def get_update_status(
    request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)], refresh: bool = False
) -> UpdateStatusOut:
    """Plain `def`, so a slow GitHub holds up a worker thread and nothing else."""
    checker: UpdateChecker = request.app.state.update_checker
    status = checker.check(enabled=load_settings(conn).update_check_enabled, refresh=refresh)
    return UpdateStatusOut(
        state=status.state,
        latest_version=status.latest_version,
        latest_release_notes_url=status.latest_release_notes_url,
        checked_at=status.checked_at,
    )
