"""Asks GitHub whether a newer release exists, at most once a day and only when someone looks."""

import json
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import httpx2

from hoopshelf.about import release_notes_url
from hoopshelf.ai.client import content_encoding
from hoopshelf.ai.deadline import DeadlineTransport

REQUEST_TIMEOUT_SECONDS = 5.0
MAX_ANSWER_BYTES = 64 * 1024
SUCCESS_CACHE = timedelta(hours=24)
FAILURE_CACHE = timedelta(hours=1)
REFRESH_INTERVAL = timedelta(minutes=1)

RELEASE_VERSION = re.compile(r"\d+\.\d+\.\d+")
RELEASE_TAG = re.compile(r"v(\d+\.\d+\.\d+)")

UpdateState = Literal["up_to_date", "update_available", "not_a_release", "failed", "off"]


@dataclass(frozen=True)
class UpdateStatus:
    state: UpdateState
    latest_version: str | None = None
    latest_release_notes_url: str | None = None
    checked_at: str | None = None


OFF = UpdateStatus("off")


class _UnusableAnswer(Exception):
    pass


def is_release_version(version: str) -> bool:
    return RELEASE_VERSION.fullmatch(version) is not None


def _now() -> datetime:
    return datetime.now(UTC)


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


class UpdateChecker:
    def __init__(
        self,
        url: str,
        version: str,
        *,
        transport: httpx2.BaseTransport | None = None,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._url = url
        self._version = version
        self._transport = transport
        self._clock = clock
        self._lock = threading.Lock()
        self._status: UpdateStatus | None = None
        self._valid_until = datetime.min.replace(tzinfo=UTC)
        self._last_request_at = datetime.min.replace(tzinfo=UTC)

    def check(self, *, enabled: bool, refresh: bool = False) -> UpdateStatus:
        if not enabled:
            return OFF
        with self._lock:
            now = self._clock()
            expired = self._status is None or now >= self._valid_until
            may_refresh = refresh and now - self._last_request_at >= REFRESH_INTERVAL
            if self._status is not None and not (expired or may_refresh):
                return self._status
            return self._ask(now)

    def forget(self) -> None:
        """Drops the stored answer and the refresh limit."""
        with self._lock:
            self._status = None
            self._valid_until = datetime.min.replace(tzinfo=UTC)
            self._last_request_at = datetime.min.replace(tzinfo=UTC)

    def _ask(self, now: datetime) -> UpdateStatus:
        self._last_request_at = now
        checked_at = now.isoformat(timespec="seconds")
        try:
            latest = self._latest_version()
        except httpx2.HTTPError, httpx2.InvalidURL, UnicodeError, _UnusableAnswer:
            self._status = UpdateStatus("failed", checked_at=checked_at)
            self._valid_until = now + FAILURE_CACHE
        else:
            self._status = UpdateStatus(
                self._state_against(latest),
                latest_version=latest,
                latest_release_notes_url=release_notes_url(latest),
                checked_at=checked_at,
            )
            self._valid_until = now + SUCCESS_CACHE
        return self._status

    def _state_against(self, latest: str) -> UpdateState:
        if not is_release_version(self._version):
            return "not_a_release"
        if _numbers(latest) > _numbers(self._version):
            return "update_available"
        return "up_to_date"

    def _latest_version(self) -> str:
        deadline = time.monotonic() + REQUEST_TIMEOUT_SECONDS
        headers = {
            "User-Agent": f"Hoopshelf/{self._version}",
            "Accept": "application/vnd.github+json",
            # A compressed answer could unpack far beyond the size limit, so none is accepted.
            "Accept-Encoding": "identity",
        }
        with (
            httpx2.Client(
                timeout=REQUEST_TIMEOUT_SECONDS,
                follow_redirects=False,
                trust_env=False,
                transport=self._transport or DeadlineTransport(deadline),
            ) as client,
            client.stream("GET", self._url, headers=headers) as response,
        ):
            if response.status_code != 200 or content_encoding(response) != "identity":
                raise _UnusableAnswer
            content = _read_capped(response)
        return _release_in(content)


def _read_capped(response: httpx2.Response) -> bytes:
    content = bytearray()
    for chunk in response.iter_raw():
        content += chunk
        if len(content) > MAX_ANSWER_BYTES:
            raise _UnusableAnswer
    return bytes(content)


def _release_in(content: bytes) -> str:
    try:
        answer = json.loads(content)
    except ValueError, RecursionError:
        raise _UnusableAnswer from None
    tag = answer.get("tag_name") if isinstance(answer, dict) else None
    match = RELEASE_TAG.fullmatch(tag) if isinstance(tag, str) else None
    if match is None:
        raise _UnusableAnswer
    return match.group(1)
