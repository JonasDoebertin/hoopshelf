import dataclasses

import httpx2
import pytest
from fastapi.testclient import TestClient

import hoopshelf
from hoopshelf.about.updates import UpdateChecker
from hoopshelf.db.connection import transaction
from hoopshelf.db.default_categories import DEFAULT_CATEGORIES
from hoopshelf.main import create_app
from hoopshelf.settings.store import Settings, load_settings, save_settings
from tests.ai.fake_service import mock_transport
from tests.builders.scenarios import SCENARIOS

REQUEST_HEADERS = {"X-Hoopshelf-Request": "1"}
RESET_PATH = "/api/testing/reset"
LATEST_RELEASE_PATH = "/api/testing/latest-release"


@pytest.fixture
def e2e_client(config):
    app = create_app(dataclasses.replace(config, e2e=True), start_worker=False)
    with TestClient(app, headers=REQUEST_HEADERS) as test_client:
        yield test_client


def upload(client, tmp_path, scenario):
    (tmp_path / "zips").mkdir(exist_ok=True)
    data = SCENARIOS[scenario](tmp_path / "zips" / f"{scenario}.zip").read_bytes()
    response = client.post("/api/uploads", params={"filename": f"{scenario}.zip"}, content=data)
    assert response.status_code == 202, response.json()
    return response.json()["job"]["id"]


def test_reset_does_not_exist_without_end_to_end_mode(client):
    response = client.post(RESET_PATH)

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "params": {}}}


def test_reset_empties_the_library(e2e_client, tmp_path, conn_for_client, paths):
    upload(e2e_client, tmp_path, "autumn_leaves")
    e2e_client.app.state.worker.run_pending()
    upload(e2e_client, tmp_path, "fox")
    e2e_client.app.state.worker.run_pending()
    with transaction(conn_for_client):
        save_settings(conn_for_client, {"preferred_format": "EXP"})
    (paths.incoming_dir / "leftover.zip").write_bytes(b"zip")

    response = e2e_client.post(RESET_PATH)

    assert response.status_code == 204
    assert e2e_client.get("/api/patterns").json() == {"items": [], "total": 0}
    assert conn_for_client.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 0
    assert load_settings(conn_for_client) == Settings()
    assert len(e2e_client.get("/api/categories").json()["categories"]) == len(DEFAULT_CATEGORIES)
    assert [entry.name for entry in paths.library_dir.iterdir()] == [".hoopshelf"]
    assert list(paths.incoming_dir.iterdir()) == []
    assert list(paths.previews_dir.iterdir()) == []


def test_numbering_starts_over_after_a_reset(e2e_client, tmp_path):
    upload(e2e_client, tmp_path, "autumn_leaves")
    e2e_client.app.state.worker.run_pending()
    e2e_client.post(RESET_PATH)

    job_id = upload(e2e_client, tmp_path, "autumn_leaves")
    e2e_client.app.state.worker.run_pending()

    assert e2e_client.get(f"/api/uploads/{job_id}").json()["pattern_id"] == 1


def test_reset_waits_for_running_jobs(e2e_client, tmp_path, conn_for_client):
    upload(e2e_client, tmp_path, "fox")

    response = e2e_client.post(RESET_PATH)

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "jobs_active", "params": {}}}
    assert conn_for_client.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] == 1


def test_reset_needs_the_request_header(config):
    app = create_app(dataclasses.replace(config, e2e=True), start_worker=False)
    with TestClient(app) as bare:
        response = bare.post(RESET_PATH)

    assert response.status_code == 403


def test_bare_patterns_fill_a_long_library(e2e_client):
    response = e2e_client.post("/api/testing/bare-patterns", json={"count": 70})

    assert response.status_code == 204
    listing = e2e_client.get("/api/patterns", params={"limit": 200}).json()
    assert listing["total"] == 70
    assert {item["title"] for item in listing["items"]} == {
        f"Pattern {number:03d}" for number in range(1, 71)
    }
    assert {item["status"] for item in listing["items"]} == {"saved"}
    assert e2e_client.get("/api/patterns", params={"q": "Pattern 007"}).json()["total"] == 1


def test_bare_patterns_do_not_exist_without_end_to_end_mode(client):
    assert client.post("/api/testing/bare-patterns", json={"count": 1}).status_code == 404


def test_the_fake_release_answers_with_the_running_version_by_default(e2e_client):
    response = e2e_client.get(LATEST_RELEASE_PATH)

    assert response.json() == {"tag_name": f"v{hoopshelf.__version__}"}


def test_the_fake_release_can_be_a_tag_or_an_error_status(e2e_client):
    e2e_client.put(LATEST_RELEASE_PATH, json={"tag_name": "v9.9.9"})
    assert e2e_client.get(LATEST_RELEASE_PATH).json() == {"tag_name": "v9.9.9"}

    e2e_client.put(LATEST_RELEASE_PATH, json={"status": 503})
    assert e2e_client.get(LATEST_RELEASE_PATH).status_code == 503


@pytest.mark.parametrize("body", [{}, {"tag_name": "v1.0.0", "status": 500}, {"status": 200}])
def test_the_fake_release_needs_a_tag_or_a_status(e2e_client, body):
    assert e2e_client.put(LATEST_RELEASE_PATH, json=body).status_code == 422


def test_reset_forgets_the_fake_release_and_the_update_check(e2e_client, monkeypatch):
    requests = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json={"tag_name": "v9.9.9"})

    e2e_client.app.state.update_checker = UpdateChecker(
        "https://updates.example.test/", "0.1.0", transport=mock_transport(answer)
    )
    e2e_client.put(LATEST_RELEASE_PATH, json={"tag_name": "v9.9.9"})
    e2e_client.get("/api/about/update")
    assert e2e_client.get("/api/about/update", params={"refresh": "true"}).json()["state"] == (
        "update_available"
    )
    assert len(requests) == 1

    e2e_client.post(RESET_PATH)

    assert e2e_client.get(LATEST_RELEASE_PATH).json() == {"tag_name": f"v{hoopshelf.__version__}"}
    e2e_client.get("/api/about/update", params={"refresh": "true"})
    assert len(requests) == 2
