from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from hoopshelf.api.error_shape import error_response

REQUEST_HEADER = "x-hoopshelf-request"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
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
