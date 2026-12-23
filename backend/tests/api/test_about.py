import httpx2

import hoopshelf
from hoopshelf.about.updates import UpdateChecker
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
        "library_count": 0,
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
