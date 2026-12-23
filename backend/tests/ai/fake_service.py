import json
import socket
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx2

DEFAULT_SUGGESTION = {
    "title": "Autumn Leaves Set",
    "category": "Seasons",
    "tags": ["leaf", "autumn"],
}


def chat_completion(payload: dict) -> dict:
    return {"choices": [{"message": {"content": json.dumps(payload)}, "finish_reason": "stop"}]}


HOLD_SECONDS = 10


class FakeAiService:
    """An OpenAI-compatible endpoint on localhost that answers with a fixed suggestion."""

    def __init__(self) -> None:
        self.suggestion: dict = DEFAULT_SUGGESTION
        self.status = 200
        self.requests: list[dict] = []
        self.holding = False
        self.trickle_seconds: float | None = None
        self.trickle_headers = False
        self.body: bytes | None = None
        self.extra_headers: dict[str, str] = {}
        self.received = threading.Event()
        self.released = threading.Event()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler_class())
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}/v1/chat/completions"

    def start(self) -> None:
        self._thread.start()

    def hold(self) -> None:
        """Keep the next answers back until `release` is called."""
        self.holding = True

    def release(self) -> None:
        self.released.set()

    def stop(self) -> None:
        self.released.set()
        self._server.shutdown()
        self._server.server_close()

    def _handler_class(self) -> type[BaseHTTPRequestHandler]:
        service = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                service.requests.append(
                    {
                        "headers": dict(self.headers),
                        "body": json.loads(self.rfile.read(length)),
                    }
                )
                if service.holding:
                    service.received.set()
                    service.released.wait(HOLD_SECONDS)
                body = service.body
                if body is None:
                    body = json.dumps(chat_completion(service.suggestion)).encode()
                headers = {
                    "Content-Type": "application/json",
                    "Content-Length": str(len(body)),
                    **service.extra_headers,
                }
                head = "".join(
                    [f"HTTP/1.1 {service.status} Answer\r\n"]
                    + [f"{name}: {value}\r\n" for name, value in headers.items()]
                    + ["\r\n"]
                ).encode()
                if service.trickle_seconds is None:
                    self.wfile.write(head + body)
                elif service.trickle_headers:
                    self._trickle(head + body, service.trickle_seconds)
                else:
                    self.wfile.write(head)
                    self._trickle(body, service.trickle_seconds)

            def _trickle(self, data: bytes, pause_seconds: float) -> None:
                """Send one byte at a time, as a stalling proxy might."""
                try:
                    for byte in data:
                        self.wfile.write(bytes([byte]))
                        self.wfile.flush()
                        time.sleep(pause_seconds)
                except OSError:
                    return

            def log_message(self, format: str, *args: object) -> None:
                pass

        return Handler


def closed_port_url() -> str:
    """A URL on localhost where nothing listens, so connecting is refused."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    return f"http://127.0.0.1:{port}/v1/chat/completions"


def mock_transport(handler: Callable[[httpx2.Request], httpx2.Response]) -> httpx2.MockTransport:
    """A mock transport whose answers arrive as a stream, the way a server sends them.

    A response built from `content` or `json` is read at once, so it could not be
    streamed again by the client.
    """

    def answer_as_stream(request: httpx2.Request) -> httpx2.Response:
        response = handler(request)
        if not response.is_stream_consumed:
            return response
        return httpx2.Response(
            response.status_code,
            headers=response.headers,
            stream=httpx2.ByteStream(response.content),
        )

    return httpx2.MockTransport(answer_as_stream)
