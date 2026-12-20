from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from hoopshelf.api.security import is_api_path

NO_STORE = "no-store"
REVALIDATE = "no-cache"
IMMUTABLE_ASSET_PREFIX = "/_app/immutable/"
SUCCESS_STATUSES = frozenset({200, 304})


def cache_policy(path: str, status_code: int, content_type: str) -> str | None:
    if is_api_path(path):
        return NO_STORE
    if content_type.startswith("text/html"):
        return REVALIDATE
    if status_code not in SUCCESS_STATUSES:
        return None
    if path.startswith(IMMUTABLE_ASSET_PREFIX):
        return "public, max-age=31536000, immutable"
    return REVALIDATE


class AddCacheHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_cache_header(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                policy = cache_policy(
                    scope["path"], message["status"], headers.get("content-type", "")
                )
                if policy and "cache-control" not in headers:
                    headers["Cache-Control"] = policy
            await send(message)

        await self.app(scope, receive, send_with_cache_header)
