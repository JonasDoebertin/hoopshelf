import logging

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel

from hoopshelf import main
from hoopshelf.api.errors import ApiError
from hoopshelf.main import create_app


class Payload(BaseModel):
    name: str


@pytest.fixture
def error_client(config, monkeypatch):
    router = APIRouter(prefix="/api/_test")

    @router.post("/validated")
    def validated(payload: Payload) -> None:
        return None

    @router.get("/api-error")
    def api_error() -> None:
        raise ApiError(409, "category_exists", {"name": "Animals"})

    @router.get("/crash")
    def crash() -> None:
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(main, "API_ROUTERS", [*main.API_ROUTERS, router])
    app = create_app(config)
    with TestClient(
        app, headers={"X-Hoopshelf-Request": "1"}, raise_server_exceptions=False
    ) as test_client:
        yield test_client


def test_api_error_uses_the_error_shape(error_client):
    response = error_client.get("/api/_test/api-error")
    assert response.status_code == 409
    assert response.json() == {"error": {"code": "category_exists", "params": {"name": "Animals"}}}


def test_validation_error_is_invalid_request(error_client):
    response = error_client.post("/api/_test/validated", json={})
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "invalid_request"
    assert body["params"]["fields"] == [{"location": ["body", "name"], "type": "missing"}]


def test_unexpected_error_hides_the_exception_and_is_logged(error_client, caplog):
    with caplog.at_level(logging.ERROR):
        response = error_client.get("/api/_test/crash")
    assert response.status_code == 500
    assert response.json() == {"error": {"code": "internal_error", "params": {}}}
    assert "secret internal detail" not in response.text
    assert "secret internal detail" in caplog.text


def test_unexpected_error_still_carries_security_headers(error_client):
    response = error_client.get("/api/_test/crash")
    assert response.headers["x-content-type-options"] == "nosniff"


def test_unexpected_error_is_never_stored(error_client):
    assert error_client.get("/api/_test/crash").headers["cache-control"] == "no-store"


def test_bare_api_path_is_a_json_404(client):
    response = client.get("/api")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unknown_api_path_is_a_json_404(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "params": {}}}


def test_wrong_method_on_a_real_route_is_a_405(client):
    response = client.post("/api/health")
    assert response.status_code == 405
    assert response.headers["allow"] == "GET, HEAD"
    assert response.json() == {
        "error": {"code": "method_not_allowed", "params": {"allowed": ["GET", "HEAD"]}}
    }


def test_api_catch_all_is_the_last_route(config):
    assert create_app(config).routes[-1].path == "/api/{rest:path}"
