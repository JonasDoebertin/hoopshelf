import sqlite3
from collections.abc import Iterator

from fastapi import Request

from hoopshelf.db.connection import connect

SHARED_CONNECTION_KEY = "db"


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    """One connection per request: the one the session check opened, else a new one."""
    shared = getattr(request.state, SHARED_CONNECTION_KEY, None)
    if shared is not None:
        yield shared
        return
    conn = connect(request.app.state.paths.db_file)
    try:
        yield conn
    finally:
        conn.close()
