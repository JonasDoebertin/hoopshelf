import re
import sqlite3
import threading

from starlette import status
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection, Request
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from hoopshelf.api.deps import SHARED_CONNECTION_KEY
from hoopshelf.api.error_shape import error_response
from hoopshelf.db.connection import connect
from hoopshelf.db.sessions import SESSION_LIFETIME, SessionUse, use_session
from hoopshelf.settings.password import password_source
from hoopshelf.settings.store import load_settings

REQUEST_HEADER = "x-hoopshelf-request"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
SESSION_COOKIE = "hoopshelf_session"
OPEN_API_ROUTES = frozenset(
    {
        ("GET", "/api/health"),
        ("HEAD", "/api/health"),
        ("GET", "/api/session"),
        ("HEAD", "/api/session"),
        ("POST", "/api/session"),
        # Only mounted in end-to-end mode, where the app asks it without a session.
        ("GET", "/api/testing/latest-release"),
    }
)
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "SAMEORIGIN",
}
MAX_REQUEST_BODY_BYTES = 256 * 1024
STREAMED_API_ROUTES = re.compile(r"POST (/api/uploads|/api/patterns/[0-9]+/files)")


def is_api_path(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


class LimitRequestBody:
    """Turns away API request bodies above a small limit before anything reads them.

    The sign-in is open to anyone, so its body must not be able to fill the memory. A body
    without a declared length is cut off once it passes the limit. Uploads stream to disk and
    keep their own, much higher limit."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self.applies_to(scope):
            await self.app(scope, receive, send)
            return
        if declared_length(scope) > MAX_REQUEST_BODY_BYTES:
            await self.refuse(scope, receive, send)
            return
        received_bytes = 0
        exceeded = False
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received_bytes, exceeded
            if exceeded:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > MAX_REQUEST_BODY_BYTES:
                    exceeded = True
                    return {"type": "http.disconnect"}
            return message

        async def send_unless_exceeded(message: Message) -> None:
            nonlocal response_started
            if exceeded and not response_started:
                return
            response_started = response_started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, limited_receive, send_unless_exceeded)
        except Exception:
            if not exceeded or response_started:
                raise
        if exceeded and not response_started:
            await self.refuse(scope, receive, send)

    @staticmethod
    def applies_to(scope: Scope) -> bool:
        if scope["type"] != "http" or not is_api_path(scope["path"]):
            return False
        return not STREAMED_API_ROUTES.fullmatch(f"{scope['method']} {scope['path']}")

    @staticmethod
    async def refuse(scope: Scope, receive: Receive, send: Send) -> None:
        await error_response(413, "request_too_large")(scope, receive, send)


def declared_length(scope: Scope) -> int:
    value = Request(scope).headers.get("content-length", "")
    return int(value) if value.isascii() and value.isdigit() else 0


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


class PasswordState:
    """Remembers whether a password is active, so an open instance skips the database.

    Every change of the password forgets the answer. A lookup that started before the
    change cannot store its outdated answer afterwards. The answer lives in this process
    only, which holds because the app runs as exactly one process."""

    def __init__(self) -> None:
        self._active: bool | None = None
        self._generation = 0
        self._lock = threading.Lock()

    @property
    def active(self) -> bool | None:
        return self._active

    @property
    def generation(self) -> int:
        return self._generation

    def remember(self, generation: int, active: bool) -> None:
        with self._lock:
            if generation == self._generation:
                self._active = active

    def forget(self) -> None:
        with self._lock:
            self._generation += 1
            self._active = None


class RequireSession:
    """While a password is active, every API route but the open ones needs a signed-in browser.

    A request that passes hands its connection on to the route (see `get_db`), and a session
    refreshed on the way gets its cookie issued again with a fresh lifetime."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self.needs_session(scope):
            await self.app(scope, receive, send)
            return
        connection = HTTPConnection(scope)
        if connection.app.state.password_state.active is False:
            await self.app(scope, receive, send)
            return
        conn = await run_in_threadpool(connect, connection.app.state.paths.db_file)
        try:
            use = await run_in_threadpool(check_access, conn, connection)
            if use is SessionUse.INVALID:
                await self.reject(scope, receive, send)
                return
            scope.setdefault("state", {})[SHARED_CONNECTION_KEY] = conn
            if use is SessionUse.REFRESHED and scope["type"] == "http":
                send = with_session_cookie(send, connection, connection.cookies[SESSION_COOKIE])
            await self.app(scope, receive, send)
        finally:
            conn.close()

    @staticmethod
    def needs_session(scope: Scope) -> bool:
        if scope["type"] not in ("http", "websocket") or not is_api_path(scope["path"]):
            return False
        return (scope.get("method"), scope["path"]) not in OPEN_API_ROUTES

    @staticmethod
    async def reject(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "websocket":
            await WebSocketClose(code=status.WS_1008_POLICY_VIOLATION)(scope, receive, send)
        else:
            await error_response(401, "sign_in_required")(scope, receive, send)


def check_access(conn: sqlite3.Connection, connection: HTTPConnection) -> SessionUse:
    """Whether the request may pass: always without a password, else with a valid session."""
    state: PasswordState = connection.app.state.password_state
    active = state.active
    if active is None:
        generation = state.generation
        active = password_source(connection.app.state.config, load_settings(conn)) is not None
        state.remember(generation, active)
    if not active:
        return SessionUse.VALID
    return session_use(conn, connection)


def session_use(conn: sqlite3.Connection, connection: HTTPConnection) -> SessionUse:
    """Checks the session cookie of the request. Runs outside a transaction on purpose: its
    only write is one statement at most once an hour, and most calls only read."""
    token = connection.cookies.get(SESSION_COOKIE)
    if not token:
        return SessionUse.INVALID
    return use_session(conn, token, connection.app.state.clock())


def with_session_cookie(send: Send, connection: HTTPConnection, token: str) -> Send:
    """Adds the session cookie to the response unless the route set or cleared it itself."""

    async def send_with_cookie(message: Message) -> None:
        if message["type"] == "http.response.start":
            headers = MutableHeaders(scope=message)
            if not any(
                value.startswith(f"{SESSION_COOKIE}=") for value in headers.getlist("set-cookie")
            ):
                for value in session_cookie_values(connection, token):
                    headers.append("set-cookie", value)
        await send(message)

    return send_with_cookie


def session_cookie_values(connection: HTTPConnection, token: str) -> list[str]:
    response = Response()
    set_session_cookie(response, connection, token)
    return [
        value.decode("latin-1") for name, value in response.raw_headers if name == b"set-cookie"
    ]


def set_session_cookie(response: Response, request: HTTPConnection, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path="/",
        secure=is_https(request),
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response, request: HTTPConnection) -> None:
    response.delete_cookie(
        SESSION_COOKIE, path="/", secure=is_https(request), httponly=True, samesite="lax"
    )


def is_https(request: HTTPConnection) -> bool:
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip()
    return request.url.scheme == "https" or forwarded_proto.lower() == "https"
