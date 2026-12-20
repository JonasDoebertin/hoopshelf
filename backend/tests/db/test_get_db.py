import sqlite3
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from hoopshelf.api.deps import get_db
from hoopshelf.db.connection import connect


def test_get_db_closes_connection_when_route_raises(config, monkeypatch):
    opened = []

    def tracking_connect(db_file):
        conn = connect(db_file)
        opened.append(conn)
        return conn

    monkeypatch.setattr("hoopshelf.api.deps.connect", tracking_connect)
    app = FastAPI()
    app.state.paths = type("StubPaths", (), {"db_file": config.data_dir / "test.db"})()

    @app.get("/boom")
    def boom(db: Annotated[sqlite3.Connection, Depends(get_db)]):
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        TestClient(app).get("/boom")

    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError):
        opened[0].execute("SELECT 1")
