import dataclasses

import pytest
from fastapi.testclient import TestClient

from hoopshelf.db.connection import transaction
from hoopshelf.main import create_app
from hoopshelf.settings.store import Settings, load_settings, save_settings
from tests.builders.scenarios import SCENARIOS

REQUEST_HEADERS = {"X-Hoopshelf-Request": "1"}
RESET_PATH = "/api/testing/reset"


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


def test_preferred_format_can_be_set_for_end_to_end_runs(e2e_client, conn_for_client):
    response = e2e_client.post("/api/testing/settings", json={"preferred_format": "EXP"})

    assert response.status_code == 204
    assert load_settings(conn_for_client).preferred_format == "EXP"


def test_an_unknown_preferred_format_is_refused(e2e_client, conn_for_client):
    response = e2e_client.post("/api/testing/settings", json={"preferred_format": "XYZ"})

    assert response.status_code == 422
    assert load_settings(conn_for_client) == Settings()


def test_settings_cannot_be_set_without_end_to_end_mode(client):
    response = client.post("/api/testing/settings", json={"preferred_format": "EXP"})

    assert response.status_code == 404
