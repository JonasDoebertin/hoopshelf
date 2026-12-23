import dataclasses
import json

import httpx2
from fastapi.testclient import TestClient

import hoopshelf
from hoopshelf.about.updates import UpdateChecker
from hoopshelf.main import create_app
from tests.ai.fake_service import mock_transport


def use_version(client, monkeypatch, version: str, **checker_options) -> None:
    monkeypatch.setattr(hoopshelf, "__version__", version)
    client.app.state.update_checker = UpdateChecker(
        "https://updates.example.test/", version, **checker_options
    )


def test_about_reports_version_and_links(client, monkeypatch):
    monkeypatch.setattr(hoopshelf, "__version__", "0.1.0")
    monkeypatch.setattr(hoopshelf, "__revision__", "abc1234")

    body = client.get("/api/about").json()

    assert body == {
        "version": "0.1.0",
        "revision": "abc1234",
        "is_release": True,
        "maker_name": "Jonas Döbertin",
        "maker_url": "https://github.com/JonasDoebertin",
        "repository_url": "https://github.com/JonasDoebertin/hoopshelf",
        "release_notes_url": "https://github.com/JonasDoebertin/hoopshelf/releases/tag/v0.1.0",
        "license": "MIT",
        "library_count": len(listed_packages(client)),
    }


def test_about_has_no_release_notes_for_other_builds(client, monkeypatch):
    monkeypatch.setattr(hoopshelf, "__version__", "edge")

    body = client.get("/api/about").json()

    assert body["is_release"] is False
    assert body["release_notes_url"] is None


def test_update_route_uses_the_setting(client, monkeypatch):
    requests = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json={"tag_name": "v0.2.0"})

    use_version(client, monkeypatch, "0.1.0", transport=mock_transport(answer))
    client.patch("/api/settings", json={"update_check_enabled": False})

    body = client.get("/api/about/update", params={"refresh": "true"}).json()

    assert body["state"] == "off"
    assert requests == []


def test_update_route_reports_a_newer_release(client, monkeypatch):
    answer = httpx2.Response(200, json={"tag_name": "v0.2.0"})
    use_version(client, monkeypatch, "0.1.0", transport=mock_transport(lambda _: answer))

    body = client.get("/api/about/update").json()

    assert body["state"] == "update_available"
    assert body["latest_version"] == "0.2.0"
    assert body["latest_release_notes_url"].endswith("/releases/tag/v0.2.0")
    assert body["checked_at"]


def listed_packages(client) -> list[dict]:
    groups = client.get("/api/about/licenses").json()["groups"]
    return [package for group in groups for package in group["packages"]]


def test_license_list_groups_and_ids(client):
    groups = client.get("/api/about/licenses").json()["groups"]

    assert [group["id"] for group in groups] == ["app", "interface"]
    ids = [package["id"] for package in listed_packages(client)]
    assert ids == list(range(1, len(ids) + 1))
    app_names = [package["name"].lower() for package in groups[0]["packages"]]
    assert app_names == sorted(app_names)
    assert {"fastapi", "pillow"} <= set(app_names)


def test_library_count_counts_both_groups(client):
    assert client.get("/api/about").json()["library_count"] == len(listed_packages(client))


def test_own_license_is_id_zero(client, monkeypatch):
    monkeypatch.setattr(hoopshelf, "__version__", "0.1.0")

    body = client.get("/api/about/licenses/0").json()

    assert (body["id"], body["name"], body["version"], body["license"]) == (
        0,
        "Hoopshelf",
        "0.1.0",
        "MIT",
    )
    assert "MIT License" in body["text"]
    assert 0 not in [package["id"] for package in listed_packages(client)]


def test_license_text_of_a_library(client):
    package = listed_packages(client)[0]

    body = client.get(f"/api/about/licenses/{package['id']}").json()

    assert body["name"] == package["name"]
    assert body["text"]


def test_unknown_license_is_not_found(client):
    response = client.get("/api/about/licenses/9999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "license_not_found"


def test_interface_group_comes_from_the_frontend_build(config, tmp_path):
    build = tmp_path / "build"
    build.mkdir()
    (build / "index.html").write_text("<html></html>")
    (build / "licenses.json").write_text(
        json.dumps(
            [
                {"name": "svelte", "version": "5.0.0", "license": "MIT", "text": "Svelte text"},
                {"name": "Alpha", "version": "1.0.0", "license": "ISC", "text": "Alpha text"},
            ]
        )
    )
    app = create_app(dataclasses.replace(config, frontend_dir=build), start_worker=False)

    with TestClient(app, headers={"X-Hoopshelf-Request": "1"}) as client:
        interface = client.get("/api/about/licenses").json()["groups"][1]
        text = client.get(f"/api/about/licenses/{interface['packages'][1]['id']}").json()

    assert [package["name"] for package in interface["packages"]] == ["Alpha", "svelte"]
    assert text["text"] == "Svelte text"


def test_interface_group_is_empty_without_a_frontend_build(client):
    assert client.get("/api/about/licenses").json()["groups"][1]["packages"] == []
