import ssl
import time

import httpcore2
import pytest

from hoopshelf.ai.deadline import _DeadlineStream


class FakeStream(httpcore2.NetworkStream):
    def __init__(self, tls_error: Exception | None = None) -> None:
        self.tls_error = tls_error
        self.closed = False

    def close(self) -> None:
        self.closed = True

    def start_tls(self, ssl_context, server_hostname=None, timeout=None):
        if self.tls_error:
            raise self.tls_error
        return FakeStream()


def deadline_stream(inner: FakeStream) -> _DeadlineStream:
    return _DeadlineStream(inner, time.monotonic() + 10)


def test_a_failed_tls_handshake_closes_the_underlying_stream():
    inner = FakeStream(tls_error=httpcore2.ConnectTimeout("handshake timed out"))
    with pytest.raises(httpcore2.ConnectTimeout):
        deadline_stream(inner).start_tls(ssl.create_default_context(), "ai.example.test")
    assert inner.closed


def test_a_successful_tls_handshake_leaves_the_stream_open():
    inner = FakeStream()
    secured = deadline_stream(inner).start_tls(ssl.create_default_context(), "ai.example.test")
    assert isinstance(secured, _DeadlineStream)
    assert not inner.closed


def test_a_deadline_that_passed_before_the_handshake_closes_the_underlying_stream():
    inner = FakeStream()
    expired = _DeadlineStream(inner, time.monotonic() - 1)
    with pytest.raises(httpcore2.ConnectTimeout):
        expired.start_tls(ssl.create_default_context(), "ai.example.test")
    assert inner.closed
