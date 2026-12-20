import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from hoopshelf.api import health
from hoopshelf.config import Config, load_config
from hoopshelf.db.connection import connect
from hoopshelf.db.migrate import migrate
from hoopshelf.paths import Paths

ALL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.paths.ensure_directories()
    conn = connect(app.state.paths.db_file)
    try:
        migrate(conn)
    finally:
        conn.close()
    yield


def create_app(config: Config) -> FastAPI:
    app = FastAPI(
        title="Hoopshelf",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.config = config
    app.state.paths = Paths(config)
    app.include_router(health.router)
    register_api_not_found(app)
    if config.frontend_dir and config.frontend_dir.is_dir():
        serve_frontend(app, config.frontend_dir)
    return app


def register_api_not_found(app: FastAPI) -> None:
    @app.api_route("/api/{rest:path}", methods=ALL_METHODS, include_in_schema=False)
    def unknown_api_path(rest: str) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"error": {"code": "not_found", "params": {}}},
        )


def serve_frontend(app: FastAPI, frontend_dir: Path) -> None:
    app.frontend("/", directory=frontend_dir, fallback="index.html")


def create_default_app() -> FastAPI:
    return create_app(load_config(os.environ))
