import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

import hoopshelf
from hoopshelf.api.deps import get_db
from hoopshelf.api.schemas import SessionOut
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api")


@router.get("/session", operation_id="get_session", response_model=SessionOut)
def get_session(conn: Annotated[sqlite3.Connection, Depends(get_db)]) -> SessionOut:
    return SessionOut(
        password_required=False,
        signed_in=True,
        language=load_settings(conn).language,
        version=hoopshelf.__version__,
    )
