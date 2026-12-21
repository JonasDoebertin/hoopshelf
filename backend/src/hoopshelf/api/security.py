import sqlite3
from contextlib import closing

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from hoopshelf.api.error_shape import error_response
from hoopshelf.db.connection import connect
from hoopshelf.db.sessions import SESSION_LIFETIME, touch_session
from hoopshelf.settings.password import password_source
from hoopshelf.settings.store import load_settings

REQUEST_HEADER = "x-hoopshelf-request"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
SESSION_COOKIE = "hoopshelf_session"
OPEN_API_ROUTES = frozenset(
    {("GET", "/api/health"), ("GET", "/api/session"), ("POST", "/api/session")}
)
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "SAMEORIGIN",
}


def is_api_path(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


class RequireRequestHeader:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and self.is_rejected(scope):
            response = error_response(403, "missing_request_header")
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)

    @staticmethod
    def is_rejected(scope: Scope) -> bool:
        if not is_api_path(scope["path"]) or scope["method"] in SAFE_METHODS:
            return False
        return Request(scope).headers.get(REQUEST_HEADER) != "1"


class AddSecurityHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequireSession:
    """While a password is active, every API route but the open ones needs a signed-in browser."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and self.needs_session(scope):
            request = Request(scope)
            if not await run_in_threadpool(has_access, request):
                response = error_response(401, "sign_in_required")
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)

    @staticmethod
    def needs_session(scope: Scope) -> bool:
        return (
            is_api_path(scope["path"]) and (scope["method"], scope["path"]) not in OPEN_API_ROUTES
        )


def has_access(request: Request) -> bool:
    with closing(connect(request.app.state.paths.db_file)) as conn:
        settings = load_settings(conn)
        if password_source(request.app.state.config, settings) is None:
            return True
        return is_signed_in(conn, request)


def is_signed_in(conn: sqlite3.Connection, request: Request) -> bool:
    """Whether the request carries a valid session cookie. Runs outside a transaction on
    purpose: its only write is one statement, and most calls only read."""
    token = request.cookies.get(SESSION_COOKIE)
    return bool(token) and touch_session(conn, token, request.app.state.clock())


def set_session_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        secure=is_https(request),
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        SESSION_COOKIE, path="/", secure=is_https(request), httponly=True, samesite="lax"
    )


def is_https(request: Request) -> bool:
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip()
    return request.url.scheme == "https" or forwarded_proto.lower() == "https"
