import json
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import httpx2

from hoopshelf.ai.deadline import DeadlineTransport
from hoopshelf.ai.prompt import SuggestionRequest, build_body, build_messages

# Each wait may take as long as TIMEOUT allows; the whole request ends at the deadline.
TIMEOUT = httpx2.Timeout(60.0, connect=10.0)
REQUEST_DEADLINE_SECONDS = 70.0
MAX_REPLY_BYTES = 1024 * 1024
NO_IMAGE_RETRY_EXCLUDED_STATUSES = {401, 403, 429}
CONNECTION_TEST_MESSAGES = [{"role": "user", "content": "Reply with OK."}]

MAX_TITLE_CHARS = 200
MAX_CATEGORY_CHARS = 60
MAX_TAGS = 10
MAX_TAG_CHARS = 50

ErrorCode = Literal["unreachable", "timeout", "http_error", "invalid_response"]


@dataclass(frozen=True)
class AiConfig:
    endpoint_url: str
    api_key: str
    extra_params: Mapping[str, object]


@dataclass(frozen=True)
class Suggestion:
    title: str | None
    category: str | None
    tags: tuple[str, ...]


@dataclass(frozen=True)
class ConnectionTest:
    ok: bool
    latency_ms: int | None
    error_code: ErrorCode | None
    status: int | None = None


class AiError(Exception):
    def __init__(self, code: ErrorCode, params: dict | None = None):
        super().__init__(code)
        self.code = code
        self.params = params or {}


def request_suggestions(
    config: AiConfig,
    request: SuggestionRequest,
    *,
    transport: httpx2.BaseTransport | None = None,
) -> Suggestion:
    try:
        reply = _post(config, build_messages(request), transport)
    except AiError as error:
        if not (request.images_jpeg and _is_retryable_without_images(error)):
            raise
        try:
            reply = _post(config, build_messages(request, include_images=False), transport)
        except AiError as retry_error:
            error.add_note(
                f"The retry without images failed too: {retry_error.code} {retry_error.params}"
            )
            raise error from None
    return parse_reply(reply)


def test_connection(
    config: AiConfig, *, transport: httpx2.BaseTransport | None = None
) -> ConnectionTest:
    started = time.monotonic()
    try:
        reply = _post(config, CONNECTION_TEST_MESSAGES, transport)
    except AiError as error:
        return ConnectionTest(False, None, error.code, error.params.get("status"))
    if not (isinstance(reply, dict) and isinstance(reply.get("choices"), list)):
        return ConnectionTest(False, None, "invalid_response")
    return ConnectionTest(True, round((time.monotonic() - started) * 1000), None)


def parse_reply(body: object) -> Suggestion:
    try:
        content = body["choices"][0]["message"]["content"]  # type: ignore[index]
        start, end = content.index("{"), content.rindex("}")
        data = json.loads(content[start : end + 1])
        if not isinstance(data, dict):
            raise TypeError
        return Suggestion(
            title=_optional_text(data.get("title"), MAX_TITLE_CHARS),
            category=_optional_text(data.get("category"), MAX_CATEGORY_CHARS),
            tags=_tags(data.get("tags")),
        )
    except KeyError, IndexError, TypeError, ValueError, AttributeError, RecursionError:
        raise AiError("invalid_response") from None


def _post(config: AiConfig, messages: list[dict], transport: httpx2.BaseTransport | None) -> object:
    if config.api_key and not (config.api_key.isascii() and config.api_key.isprintable()):
        raise AiError("unreachable")
    # A compressed answer could unpack far beyond the size limit, so none is accepted.
    headers = {"Accept-Encoding": "identity"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    body = build_body(config.extra_params, messages)
    deadline = time.monotonic() + REQUEST_DEADLINE_SECONDS
    try:
        with (
            httpx2.Client(
                timeout=TIMEOUT,
                follow_redirects=False,
                trust_env=False,
                transport=transport or DeadlineTransport(deadline),
            ) as client,
            client.stream("POST", config.endpoint_url, json=body, headers=headers) as response,
        ):
            if response.status_code != 200:
                raise AiError("http_error", {"status": response.status_code})
            if content_encoding(response) != "identity":
                raise AiError("invalid_response")
            content = _read_before(response, deadline)
    except httpx2.TimeoutException:
        raise AiError("timeout") from None
    except httpx2.DecodingError:
        raise AiError("invalid_response") from None
    except httpx2.RequestError, httpx2.InvalidURL, UnicodeError:
        raise AiError("unreachable") from None
    try:
        return json.loads(content)
    except ValueError, RecursionError:
        raise AiError("invalid_response") from None


def content_encoding(response: httpx2.Response) -> str:
    return response.headers.get("content-encoding", "").strip().lower() or "identity"


def _read_before(response: httpx2.Response, deadline: float) -> bytes:
    """The answer body as sent, unless it takes longer than the deadline or grows past the limit."""
    content = bytearray()
    for chunk in response.iter_raw():
        if time.monotonic() > deadline:
            raise AiError("timeout")
        content += chunk
        if len(content) > MAX_REPLY_BYTES:
            raise AiError("invalid_response")
    return bytes(content)


def _is_retryable_without_images(error: AiError) -> bool:
    if error.code != "http_error":
        return False
    status = error.params["status"]
    return 400 <= status < 500 and status not in NO_IMAGE_RETRY_EXCLUDED_STATUSES


def _optional_text(value: object, limit: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError
    return value.strip()[:limit] or None


def _tags(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise TypeError
    tags: dict[str, None] = {}
    for item in value:
        if not isinstance(item, str):
            raise TypeError
        tag = item.strip()[:MAX_TAG_CHARS].strip()
        if tag:
            tags[tag] = None
    return tuple(tags)[:MAX_TAGS]
