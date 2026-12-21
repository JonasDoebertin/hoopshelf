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
    (frontend_dir / "_app" / "immutable").mkdir()
    (frontend_dir / "_app" / "immutable" / "chunk.js").write_text("console.log('chunk')")
    (frontend_dir / "_app" / "version.json").write_text('{"version": "1"}')
    (frontend_dir / "robots.txt").write_text("User-agent: *")
    (frontend_dir / "_app" / "app.js").write_text("console.log('app')")
    app = create_app(replace(config, frontend_dir=frontend_dir), start_worker=False)
    with TestClient(app) as client:
        yield client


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


@pytest.mark.parametrize("path", ["/", "/index.html", "/patterns/12/review"])
def test_html_must_be_revalidated(frontend_client, path):
    response = frontend_client.get(path, headers=HTML)
    assert response.headers["cache-control"] == "no-cache"


def test_immutable_assets_are_cached_for_a_year(frontend_client):
    response = frontend_client.get("/_app/immutable/chunk.js")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_missing_immutable_asset_is_not_cached(frontend_client):
    response = frontend_client.get("/_app/immutable/missing.js")
    assert response.status_code == 404
    assert "immutable" not in response.headers.get("cache-control", "")


def test_api_responses_are_never_stored(frontend_client):
    assert frontend_client.get("/api/health").headers["cache-control"] == "no-store"
    assert frontend_client.get("/api/nope").headers["cache-control"] == "no-store"


def test_frontend_responses_carry_the_security_headers(frontend_client):
    for path in ("/", "/_app/immutable/chunk.js"):
        assert (
            frontend_client.get(path, headers=HTML).headers["x-content-type-options"] == "nosniff"
        )


@pytest.mark.parametrize("path", ["/robots.txt", "/_app/version.json", "/_app/app.js"])
def test_other_static_files_are_revalidated(frontend_client, path):
    response = frontend_client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"


def test_not_modified_static_files_keep_the_revalidate_header(frontend_client):
    first = frontend_client.get("/robots.txt")
    second = frontend_client.get("/robots.txt", headers={"if-none-match": first.headers["etag"]})
    assert second.status_code == 304
    assert second.headers["cache-control"] == "no-cache"
