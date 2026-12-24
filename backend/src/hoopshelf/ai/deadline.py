"""An httpx2 transport whose every wait on the network ends at one deadline.

Timeouts in httpx2 bound each single wait, so a server that sends one byte at a time can
keep a request open for as long as it likes. Here connecting, the TLS handshake, every send
and every read wait at most until the deadline of the whole request.
"""

import ssl
import time
from collections.abc import Iterable

import httpcore2
import httpx2


def _wait_limit(deadline: float, timeout: float | None, expired: type[Exception]) -> float:
    """How long one wait may take: its own timeout, but never past the deadline."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise expired("The request ran past its deadline")
    return remaining if timeout is None else min(timeout, remaining)


class _DeadlineStream(httpcore2.NetworkStream):
    def __init__(self, stream: httpcore2.NetworkStream, deadline: float) -> None:
        self._stream = stream
        self._deadline = deadline

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        limit = _wait_limit(self._deadline, timeout, httpcore2.ReadTimeout)
        return self._stream.read(max_bytes, limit)

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        """Sends piece by piece, so a server that reads slowly cannot stretch one write."""
        sock = self._stream.get_extra_info("socket")
        view = memoryview(buffer)
        try:
            while view:
                sock.settimeout(_wait_limit(self._deadline, timeout, httpcore2.WriteTimeout))
                view = view[sock.send(view) :]
        except TimeoutError as error:
            raise httpcore2.WriteTimeout(error) from None
        except OSError as error:
            raise httpcore2.WriteError(error) from None

    def close(self) -> None:
        self._stream.close()

    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore2.NetworkStream:
        try:
            limit = _wait_limit(self._deadline, timeout, httpcore2.ConnectTimeout)
            secured = self._stream.start_tls(ssl_context, server_hostname, limit)
        except BaseException:
            self._stream.close()
            raise
        return _DeadlineStream(secured, self._deadline)

    def get_extra_info(self, info: str) -> object:
        return self._stream.get_extra_info(info)


class _DeadlineBackend(httpcore2.NetworkBackend):
    def __init__(self, deadline: float) -> None:
        self._deadline = deadline
        self._backend = httpcore2.SyncBackend()

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable | None = None,
    ) -> httpcore2.NetworkStream:
        limit = _wait_limit(self._deadline, timeout, httpcore2.ConnectTimeout)
        stream = self._backend.connect_tcp(host, port, limit, local_address, socket_options)
        return _DeadlineStream(stream, self._deadline)

    def sleep(self, seconds: float) -> None:
        self._backend.sleep(seconds)


class DeadlineTransport(httpx2.HTTPTransport):
    """The default transport, ignoring the environment, with its waits ending at `deadline`.

    `deadline` is a value of `time.monotonic()`.
    """

    def __init__(self, deadline: float) -> None:
        super().__init__(trust_env=False)
        self._pool = httpcore2.ConnectionPool(
            ssl_context=httpx2.create_ssl_context(trust_env=False),
            network_backend=_DeadlineBackend(deadline),
        )
