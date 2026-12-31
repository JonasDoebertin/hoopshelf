import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, Request
from starlette.routing import Match

import hoopshelf
from hoopshelf.about.updates import UpdateChecker
from hoopshelf.access_log import hide_successful_health_checks
from hoopshelf.ai.job import make_ai_handler
from hoopshelf.api import (
    about,
    designs,
    downloads,
    files,
    health,
    images,
    library,
    pattern_files,
    patterns,
    session,
    settings,
    suggestions,
    taxonomy,
    testing,
    uploads,
)
from hoopshelf.api.caching import AddCacheHeaders
from hoopshelf.api.errors import ApiError, register_error_handlers
from hoopshelf.api.schemas import ERROR_RESPONSES
from hoopshelf.api.security import (
    AddSecurityHeaders,
    LimitRequestBody,
    PasswordState,
    RequireRequestHeader,
    RequireSession,
)
from hoopshelf.api.session import SignInLimiter
from hoopshelf.config import Config, ConfigError, load_config
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import delete_finished_before, requeue_interrupted
from hoopshelf.db.migrate import migrate
from hoopshelf.db.sessions import delete_expired_sessions
from hoopshelf.db.taxonomy import add_default_categories_once, translate_default_categories
from hoopshelf.ingest.background import LibraryUpkeep
from hoopshelf.ingest.corrections import remove_preview_temporaries, start_repair_in_background
from hoopshelf.ingest.export import remove_leftover_archives
from hoopshelf.ingest.library import reconcile_folders, staged_job_ids
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.pipeline import make_ingest_handler
from hoopshelf.ingest.redrawing import redraw_outdated_previews
from hoopshelf.ingest.sorting import sort_outdated_patterns
from hoopshelf.jobs.worker import Worker
from hoopshelf.paths import Paths
from hoopshelf.search.index import rebuild_outdated_search_index
from hoopshelf.settings.password import (
    end_sessions_if_password_changed,
    forget_stored_password_if_env_set,
)
from hoopshelf.settings.store import load_settings

ALL_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
API_ROOT_PATH = "/api"
API_CATCH_ALL_PATH = "/api/{rest:path}"
API_ROUTERS = [
    about.router,
    health.router,
    session.router,
    library.router,
    patterns.router,
    pattern_files.router,
    suggestions.router,
    downloads.router,
    files.router,
    designs.router,
    images.router,
    uploads.router,
    taxonomy.router,
    settings.router,
]
FINISHED_JOB_RETENTION = timedelta(days=7)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    paths: Paths = app.state.paths
    prepare_storage(paths)
    prepare_sessions(paths, app.state.config, app.state.clock())
    app.state.password_state.forget()
    app.state.update_checker = UpdateChecker(
        app.state.config.update_check_url, hoopshelf.__version__
    )
    worker = Worker(
        paths.db_file,
        {
            "ingest": make_ingest_handler(paths, IngestLimits()),
            "ai_suggest": make_ai_handler(paths),
        },
    )
    upkeep = LibraryUpkeep(paths, [sort_outdated_patterns, redraw_outdated_previews])
    app.state.worker = worker
    app.state.library_upkeep = upkeep
    if app.state.start_worker:
        worker.start()
        app.state.correction_repair = start_repair_in_background(paths)
        upkeep.start()
    try:
        yield
    finally:
        upkeep.stop()
        worker.stop()


def prepare_storage(paths: Paths) -> None:
    """Bring the database and the library folders into a consistent state before serving."""
    paths.ensure_directories()
    remove_leftover_archives(paths)
    with closing(connect(paths.db_file)) as conn:
        migrate(conn)
        with transaction(conn):
            rebuild_outdated_search_index(conn)
        with transaction(conn):
            language = load_settings(conn).language
            add_default_categories_once(conn, language)
            translate_default_categories(conn, language)
        with transaction(conn):
            reconcile_folders(paths, conn)
        with transaction(conn):
            requeue_interrupted(conn)
        remove_preview_temporaries(paths)
        cutoff = datetime.now(UTC) - FINISHED_JOB_RETENTION
        with transaction(conn):
            delete_finished_before(
                conn,
                cutoff.isoformat(timespec="microseconds"),
                staged_job_ids=staged_job_ids(paths),
            )


def prepare_sessions(paths: Paths, config: Config, now: datetime) -> None:
    with closing(connect(paths.db_file)) as conn, transaction(conn):
        forget_stored_password_if_env_set(conn, config)
        end_sessions_if_password_changed(conn, config)
        delete_expired_sessions(conn, now)


def current_time() -> datetime:
    return datetime.now(UTC)


def create_app(
    config: Config,
    *,
    start_worker: bool = True,
    clock: Callable[[], datetime] = current_time,
) -> FastAPI:
    app = FastAPI(
        title="Hoopshelf",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.config = config
    app.state.paths = Paths(config)
    app.state.start_worker = start_worker
    app.state.clock = clock
    app.state.sign_in_limiter = SignInLimiter()
    app.state.password_state = PasswordState()
    app.state.latest_release = None
    register_error_handlers(app)
    app.add_middleware(RequireRequestHeader)
    app.add_middleware(RequireSession)
    app.add_middleware(LimitRequestBody)
    app.add_middleware(AddSecurityHeaders)
    app.add_middleware(AddCacheHeaders)
    for router in API_ROUTERS:
        app.include_router(router, responses=ERROR_RESPONSES)
    if config.e2e:
        app.include_router(testing.router, responses=ERROR_RESPONSES)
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
    try:
        config = load_config(os.environ)
    except ConfigError as error:
        raise SystemExit(f"Configuration error: {error}") from error
    hide_successful_health_checks()
    return create_app(config)
