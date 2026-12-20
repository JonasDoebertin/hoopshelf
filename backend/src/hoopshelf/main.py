import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from starlette.routing import Match

from hoopshelf.api import health, images, library, patterns, session
from hoopshelf.api.caching import AddCacheHeaders
from hoopshelf.api.errors import ApiError, register_error_handlers
from hoopshelf.api.schemas import ERROR_RESPONSES
from hoopshelf.api.security import AddSecurityHeaders, RequireRequestHeader
from hoopshelf.config import Config, load_config
from hoopshelf.db.connection import connect
from hoopshelf.db.migrate import migrate
from hoopshelf.paths import Paths

ALL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
API_ROOT_PATH = "/api"
API_CATCH_ALL_PATH = "/api/{rest:path}"
API_ROUTERS = [
    health.router,
    session.router,
    library.router,
    patterns.router,
    images.router,
]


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
    register_error_handlers(app)
    app.add_middleware(RequireRequestHeader)
    app.add_middleware(AddSecurityHeaders)
    app.add_middleware(AddCacheHeaders)
    for router in API_ROUTERS:
        app.include_router(router, responses=ERROR_RESPONSES)
    register_api_not_found(app)
    if config.frontend_dir and config.frontend_dir.is_dir():
        serve_frontend(app, config.frontend_dir)
    return app


def register_api_not_found(app: FastAPI) -> None:
    def unknown_api_path(request: Request) -> None:
        allowed_methods = sorted(methods_of_other_routes_matching_path(request))
        if allowed_methods:
            raise ApiError(
                405,
                "method_not_allowed",
                {"allowed": allowed_methods},
                headers={"Allow": ", ".join(allowed_methods)},
            )
        raise ApiError(404, "not_found")

    for path in (API_ROOT_PATH, API_CATCH_ALL_PATH):
        app.add_api_route(path, unknown_api_path, methods=ALL_METHODS, include_in_schema=False)


def methods_of_other_routes_matching_path(request: Request) -> set[str]:
    return {
        method
        for route in request.app.routes
        if getattr(route, "path", None) not in (API_ROOT_PATH, API_CATCH_ALL_PATH)
        for method in ALL_METHODS
        if route.matches({**request.scope, "method": method})[0] == Match.FULL
    }


def serve_frontend(app: FastAPI, frontend_dir: Path) -> None:
    app.frontend("/", directory=frontend_dir, fallback="index.html")


def create_default_app() -> FastAPI:
    return create_app(load_config(os.environ))
