import gzip
import socket
from datetime import UTC, datetime, timedelta

import httpx2
import pytest

from hoopshelf.about import updates
from hoopshelf.about.updates import UpdateChecker
from tests.ai.fake_service import mock_transport

URL = "https://updates.example.test/releases/latest"
RELEASE_NOTES = "https://github.com/JonasDoebertin/hoopshelf/releases/tag/v0.2.0"


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2027, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


class Service:
    def __init__(self, *responses: httpx2.Response) -> None:
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]


def release(tag: str) -> httpx2.Response:
    return httpx2.Response(200, json={"tag_name": tag, "html_url": "https://unused.test"})


def make_checker(
    version: str, *responses: httpx2.Response, clock: FakeClock | None = None
) -> tuple[UpdateChecker, Service]:
    service = Service(*responses)
    checker = UpdateChecker(
        URL,
        version,
        transport=mock_transport(service.handle),
        clock=clock or FakeClock(),
    )
    return checker, service


def test_newer_release_is_an_update():
    checker, _ = make_checker("0.1.0", release("v0.2.0"))

    status = checker.check(enabled=True)

    assert status.state == "update_available"
    assert status.latest_version == "0.2.0"
    assert status.latest_release_notes_url == RELEASE_NOTES
    assert status.checked_at == "2027-01-01T00:00:00+00:00"


@pytest.mark.parametrize("tag", ["v0.1.0", "v0.0.9"])
def test_same_or_older_release_is_up_to_date(tag):
    checker, _ = make_checker("0.1.0", release(tag))

    assert checker.check(enabled=True).state == "up_to_date"


def test_versions_compare_as_numbers():
    checker, _ = make_checker("0.9.0", release("v0.10.0"))

    assert checker.check(enabled=True).state == "update_available"


@pytest.mark.parametrize("version", ["edge", "pr-12", "0.0.0-dev"])
def test_non_release_builds_do_not_compare(version):
    checker, _ = make_checker(version, release("v0.2.0"))

    status = checker.check(enabled=True)

    assert status.state == "not_a_release"
    assert status.latest_version == "0.2.0"


@pytest.mark.parametrize(
    "answer",
    [
        httpx2.Response(403),
        httpx2.Response(429),
        httpx2.Response(500),
        httpx2.Response(200, content=b"<html>Not JSON</html>"),
        httpx2.Response(200, json={}),
        httpx2.Response(200, json=[]),
        httpx2.Response(200, json={"tag_name": "v0.2.0-beta"}),
        httpx2.Response(200, json={"tag_name": "0.2.0"}),
        httpx2.Response(200, json={"tag_name": 2}),
        httpx2.Response(200, content=b'{"tag_name": "v0.2.0"}' + b" " * 64 * 1024),
        httpx2.Response(200, headers={"Content-Encoding": "gzip"}, content=gzip.compress(b"{}")),
    ],
)
def test_check_fails_on_unusable_answers(answer):
    checker, _ = make_checker("0.1.0", answer)

    status = checker.check(enabled=True)

    assert status.state == "failed"
    assert status.latest_version is None
    assert status.latest_release_notes_url is None


def test_unreachable_service_fails():
    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused")

    checker = UpdateChecker(URL, "0.1.0", transport=mock_transport(refuse))

    assert checker.check(enabled=True).state == "failed"


def test_slow_service_ends_within_the_timeout(monkeypatch):
    monkeypatch.setattr(updates, "REQUEST_TIMEOUT_SECONDS", 0.3)
    with socket.create_server(("127.0.0.1", 0)) as silent_server:
        port = silent_server.getsockname()[1]
        checker = UpdateChecker(f"http://127.0.0.1:{port}/", "0.1.0")

        started = datetime.now(UTC)
        status = checker.check(enabled=True)

    assert status.state == "failed"
    assert datetime.now(UTC) - started < timedelta(seconds=3)


def test_answer_is_cached_for_a_day():
    clock = FakeClock()
    checker, service = make_checker("0.1.0", release("v0.2.0"), clock=clock)

    checker.check(enabled=True)
    clock.advance(hours=23)
    checker.check(enabled=True)
    assert len(service.requests) == 1

    clock.advance(hours=1, minutes=1)
    checker.check(enabled=True)
    assert len(service.requests) == 2


def test_failure_is_cached_for_an_hour():
    clock = FakeClock()
    checker, service = make_checker("0.1.0", httpx2.Response(500), release("v0.2.0"), clock=clock)

    assert checker.check(enabled=True).state == "failed"
    clock.advance(minutes=59)
    assert checker.check(enabled=True).state == "failed"
    assert len(service.requests) == 1

    clock.advance(minutes=2)
    assert checker.check(enabled=True).state == "update_available"
    assert len(service.requests) == 2


def test_refresh_is_limited_to_once_a_minute():
    clock = FakeClock()
    checker, service = make_checker("0.1.0", release("v0.2.0"), clock=clock)

    for _ in range(3):
        checker.check(enabled=True, refresh=True)
        clock.advance(seconds=20)
    assert len(service.requests) == 1

    clock.advance(seconds=1)
    checker.check(enabled=True, refresh=True)
    assert len(service.requests) == 2


def test_forgetting_clears_the_cache_and_the_limit():
    checker, service = make_checker("0.1.0", release("v0.2.0"))
    checker.check(enabled=True)

    checker.forget()
    checker.check(enabled=True, refresh=True)

    assert len(service.requests) == 2


@pytest.mark.parametrize("refresh", [False, True])
def test_check_off_never_calls_github(refresh):
    checker, service = make_checker("0.1.0", release("v0.2.0"))

    status = checker.check(enabled=False, refresh=refresh)

    assert status.state == "off"
    assert status.latest_version is None
    assert status.checked_at is None
    assert service.requests == []


def test_request_carries_no_library_data():
    checker, service = make_checker("0.1.0", release("v0.2.0"))

    checker.check(enabled=True)

    request = service.requests[0]
    assert request.method == "GET"
    assert request.content == b""
    assert request.url.query == b""
    assert request.headers["User-Agent"] == "Hoopshelf/0.1.0"
    assert request.headers["Accept"] == "application/vnd.github+json"
    assert set(request.headers) == {"host", "user-agent", "accept", "accept-encoding", "connection"}
