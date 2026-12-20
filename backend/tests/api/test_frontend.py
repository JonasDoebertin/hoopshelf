from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from hoopshelf.main import create_app

HTML = {"accept": "text/html"}


@pytest.fixture
def frontend_client(config, tmp_path):
    frontend_dir = tmp_path / "frontend"
    (frontend_dir / "_app").mkdir(parents=True)
    (frontend_dir / "index.html").write_text("<title>shell</title>")
    (frontend_dir / "_app" / "app.js").write_text("console.log('app')")
    return TestClient(create_app(replace(config, frontend_dir=frontend_dir)))


def test_root_serves_the_app(frontend_client):
    assert "shell" in frontend_client.get("/", headers=HTML).text


def test_client_route_falls_back_to_the_app(frontend_client):
    response = frontend_client.get("/patterns/12/review", headers=HTML)
    assert response.status_code == 200
    assert "shell" in response.text


def test_missing_asset_is_not_the_app(frontend_client):
    assert frontend_client.get("/_app/missing.js").status_code == 404


def test_unknown_api_path_is_a_json_404(frontend_client):
    response = frontend_client.get("/api/nope", headers=HTML)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_unknown_api_path_answers_every_method(frontend_client):
    response = frontend_client.post("/api/nope", headers={"X-Hoopshelf-Request": "1"})
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_api_still_answers_with_the_frontend_mounted(frontend_client):
    assert frontend_client.get("/api/health").status_code == 200


def test_unknown_api_path_is_a_json_404_without_a_frontend(client):
    response = client.get("/api/nope", headers=HTML)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_builtin_docs_paths_fall_back_to_the_app(frontend_client, path):
    response = frontend_client.get(path, headers=HTML)
    assert response.status_code == 200
    assert "shell" in response.text


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_builtin_docs_paths_are_not_served_without_a_frontend(client, path):
    assert client.get(path, headers=HTML).status_code == 404
