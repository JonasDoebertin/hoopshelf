import socket

import httpx2
import pytest

from tests.builders.scenarios import SCENARIOS


def guard_network(monkeypatch, refuse) -> list[str]:
    """Replace opening a connection and building an HTTP client; returns the attempts."""
    attempts: list[str] = []

    def guarded_connect(self, address):
        attempts.append(f"connection to {address!r}")
        refuse(f"Ingest opened a connection to {address!r}")

    def guarded_client(self, *args, **kwargs):
        attempts.append("HTTP client")
        refuse("Ingest built an HTTP client")

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(httpx2.Client, "__init__", guarded_client)
    return attempts


def refuse_quietly(message: str) -> None:
    raise ConnectionRefusedError(message)


@pytest.fixture
def no_network(monkeypatch):
    """Fail the test when anything opens a connection or builds an HTTP client.

    The attempts are checked once more at the end, because jobs run in threads of their own.
    """
    attempts = guard_network(monkeypatch, pytest.fail)
    yield
    assert attempts == []


def upload_and_ingest(client, tmp_path, scenario: str) -> dict:
    zip_path = SCENARIOS[scenario](tmp_path / f"{scenario}.zip")
    response = client.post(
        "/api/uploads", params={"filename": zip_path.name}, content=zip_path.read_bytes()
    )
    assert response.status_code == 202, response.json()
    client.app.state.worker.run_pending()
    return client.get(f"/api/uploads/{response.json()['job']['id']}").json()


@pytest.fixture(params=["never configured", "endpoint stored, AI off"])
def ai_off(request, client):
    if request.param == "endpoint stored, AI off":
        response = client.patch(
            "/api/settings",
            json={
                "ai": {
                    "enabled": False,
                    "endpoint_url": "https://ai.example.test/v1/chat/completions",
                    "api_key": "sk-stored-0123456789",
                }
            },
        )
        assert response.status_code == 200, response.json()


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_ingest_opens_no_connection(client, tmp_path, ai_off, no_network, scenario):
    job = upload_and_ingest(client, tmp_path, scenario)

    assert job["state"] == "done", job
    assert "ai_suggestions" not in {step["key"] for step in job["steps"]}
    assert client.get(f"/api/patterns/{job['pattern_id']}").json()["ai"] is None


def test_the_guard_notices_a_socket_connection(monkeypatch):
    attempts = guard_network(monkeypatch, refuse_quietly)

    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", 9), timeout=1)

    assert attempts == ["connection to ('127.0.0.1', 9)"]


def test_the_guard_notices_the_ai_service_being_asked(client, tmp_path, monkeypatch, enable_ai):
    enable_ai("http://127.0.0.1:9/v1/chat/completions")
    attempts = guard_network(monkeypatch, refuse_quietly)

    job = upload_and_ingest(client, tmp_path, "fox")

    assert attempts == ["HTTP client"]
    assert job["state"] == "done"
    assert job["steps"][-1]["state"] == "failed"
