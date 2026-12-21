import json
from collections.abc import Iterator
from dataclasses import replace

import anyio
import pytest
from fastapi.testclient import TestClient

from hoopshelf.api.schemas import PATTERN_NOTES_MAX_LENGTH
from hoopshelf.api.security import MAX_REQUEST_BODY_BYTES, LimitRequestBody
from hoopshelf.main import create_app

REQUEST_HEADERS = {"X-Hoopshelf-Request": "1"}
REQUEST_TOO_LARGE = {"error": {"code": "request_too_large", "params": {}}}
CHUNK_BYTES = 16 * 1024


def oversized_sign_in() -> bytes:
    return b'{"password": "' + b"a" * MAX_REQUEST_BODY_BYTES + b'"}'


def in_chunks(body: bytes) -> Iterator[bytes]:
    for start in range(0, len(body), CHUNK_BYTES):
        yield body[start : start + CHUNK_BYTES]


@pytest.fixture
def env_client(config):
    app = create_app(replace(config, password="hoop"), start_worker=False)
    with TestClient(app, headers=REQUEST_HEADERS) as client:
        yield client


def test_oversized_sign_in_with_a_length_is_refused(env_client):
    response = env_client.post(
        "/api/session",
        content=oversized_sign_in(),
        headers={"Content-Type": "application/json"},
    )

    assert (response.status_code, response.json()) == (413, REQUEST_TOO_LARGE)
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_oversized_sign_in_without_a_length_is_cut_off(env_client):
    response = env_client.post(
        "/api/session",
        content=in_chunks(oversized_sign_in()),
        headers={"Content-Type": "application/json"},
    )

    assert (response.status_code, response.json()) == (413, REQUEST_TOO_LARGE)


def test_sign_in_within_the_limit_still_works(env_client):
    assert env_client.post("/api/session", json={"password": "hoop"}).status_code == 204


def test_chunked_body_within_the_limit_still_works(env_client):
    body = b'{"password": "hoop"}'

    response = env_client.post(
        "/api/session", content=in_chunks(body), headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 204


def test_normal_change_still_works(client):
    response = client.patch("/api/settings", json={"language": "de"})

    assert response.status_code == 200
    assert response.json()["language"] == "de"


@pytest.mark.parametrize(
    "character",
    ["\N{SPOOL OF THREAD}", "\x01"],
    ids=["four-byte character escaped as a surrogate pair", "escaped control character"],
)
def test_longest_valid_notes_pass_the_limit(client, uploaded, character):
    pattern_id = uploaded("autumn_leaves")
    notes = character * PATTERN_NOTES_MAX_LENGTH
    body = json.dumps({"notes": notes, "title": "t" * 200}).encode()
    assert len(body) > 100 * 1024

    response = client.patch(
        f"/api/patterns/{pattern_id}",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 200, response.json()
    assert response.json()["notes"] == notes


def test_oversized_change_on_an_open_instance_is_refused(client):
    response = client.patch(
        "/api/settings",
        content=b'{"language": "' + b"d" * MAX_REQUEST_BODY_BYTES + b'"}',
        headers={"Content-Type": "application/json"},
    )

    assert (response.status_code, response.json()) == (413, REQUEST_TOO_LARGE)


def test_uploads_may_be_larger(client, tmp_path):
    zip_bytes = b"PK\x05\x06" + b"\0" * 18
    padding = b"\0" * (MAX_REQUEST_BODY_BYTES * 4)

    response = client.post(
        "/api/uploads", params={"filename": "large.zip"}, content=padding + zip_bytes
    )

    assert response.status_code != 413


def test_frontend_paths_are_not_limited():
    assert not LimitRequestBody.applies_to({"type": "http", "method": "POST", "path": "/"})


class Recorder:
    """An inner app that reads the whole body, and the endless body a visitor sends."""

    def __init__(self) -> None:
        self.entered = False
        self.received_bytes = 0
        self.sent_bytes = 0
        self.messages: list[dict] = []

    async def app(self, scope, receive, send) -> None:
        self.entered = True
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            self.received_bytes += len(message.get("body", b""))
            if not message.get("more_body", False):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"read"})

    async def endless_body(self) -> dict:
        self.sent_bytes += CHUNK_BYTES
        return {"type": "http.request", "body": b"a" * CHUNK_BYTES, "more_body": True}

    async def send(self, message) -> None:
        self.messages.append(message)


def sign_in_scope(headers: list[tuple[bytes, bytes]]) -> dict:
    return {"type": "http", "method": "POST", "path": "/api/session", "headers": headers}


def run_limited(recorder: Recorder, headers: list[tuple[bytes, bytes]]) -> None:
    limited = LimitRequestBody(recorder.app)
    anyio.run(limited, sign_in_scope(headers), recorder.endless_body, recorder.send)


def test_declared_length_over_the_limit_never_enters_the_app():
    recorder = Recorder()

    run_limited(recorder, [(b"content-length", str(MAX_REQUEST_BODY_BYTES + 1).encode())])

    assert not recorder.entered
    assert recorder.sent_bytes == 0
    assert recorder.messages[0]["status"] == 413


def test_endless_body_stops_being_read_after_the_limit():
    recorder = Recorder()

    run_limited(recorder, [])

    assert recorder.sent_bytes <= MAX_REQUEST_BODY_BYTES + CHUNK_BYTES
    assert recorder.received_bytes <= MAX_REQUEST_BODY_BYTES
    assert recorder.messages[0]["status"] == 413
    assert b"read" not in b"".join(message.get("body", b"") for message in recorder.messages)
