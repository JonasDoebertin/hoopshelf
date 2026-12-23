import dataclasses

from fastapi.testclient import TestClient

from hoopshelf.main import create_app
from hoopshelf.settings.formats import PREFERRED_FORMAT_CHOICES


def test_defaults_are_served(client):
    response = client.get("/api/settings")

    assert response.status_code == 200
    body = response.json()
    assert body["preferred_format"] == "PES"
    assert body["language"] == "en"
    assert body["password"] == {"set": False, "locked_by_env": False}
    assert body["update_check_enabled"] is True
    assert body["ai"] == {
        "enabled": False,
        "endpoint_url": None,
        "api_key_set": False,
        "api_key_last4": None,
        "extra_params": None,
    }


def test_the_eight_format_choices_come_with_their_machines(client):
    choices = client.get("/api/settings").json()["preferred_format_choices"]

    assert choices == [
        {"code": code, "machines": machines} for code, machines in PREFERRED_FORMAT_CHOICES
    ]
    assert len(choices) == 8


def test_a_new_preferred_format_shows_in_lists_from_the_next_request(client, uploaded):
    uploaded("autumn_leaves")

    response = client.patch("/api/settings", json={"preferred_format": "EXP"})

    assert response.status_code == 200
    assert response.json()["preferred_format"] == "EXP"
    item = client.get("/api/patterns").json()["items"][0]
    assert item["preferred_format"] == "EXP"
    assert item["formats"][0] == "EXP"


def test_an_unknown_preferred_format_is_refused(client):
    response = client.patch("/api/settings", json={"preferred_format": "ZZZ"})

    assert response.status_code == 422
    assert client.get("/api/settings").json()["preferred_format"] == "PES"


def test_a_new_language_shows_in_the_session(client):
    response = client.patch("/api/settings", json={"language": "de"})

    assert response.status_code == 200
    assert response.json()["language"] == "de"
    assert client.get("/api/session").json()["language"] == "de"


def test_a_regional_language_is_accepted(client):
    assert client.patch("/api/settings", json={"language": "pt-BR"}).status_code == 200


def test_a_language_that_is_not_a_code_is_refused(client):
    response = client.patch("/api/settings", json={"language": "german"})

    assert response.status_code == 422
    assert client.get("/api/session").json()["language"] == "en"


def test_changing_one_setting_keeps_the_other(client):
    client.patch("/api/settings", json={"preferred_format": "EXP"})

    body = client.patch("/api/settings", json={"language": "de"}).json()

    assert (body["preferred_format"], body["language"]) == ("EXP", "de")


def test_an_empty_change_leaves_settings_as_they_are(client):
    response = client.patch("/api/settings", json={})

    assert response.status_code == 200
    assert response.json()["preferred_format"] == "PES"


def test_settings_cannot_be_changed_without_the_request_header(bare_client):
    response = bare_client.patch("/api/settings", json={"language": "de"})

    assert response.status_code == 403


def test_the_password_from_the_environment_is_reported_as_locked(config):
    app = create_app(dataclasses.replace(config, password="secret"), start_worker=False)
    with TestClient(app, headers={"X-Hoopshelf-Request": "1"}) as client:
        client.post("/api/session", json={"password": "secret"})
        body = client.get("/api/settings").json()

    assert body["password"] == {"set": True, "locked_by_env": True}


def test_update_check_setting_round_trips(client):
    response = client.patch("/api/settings", json={"update_check_enabled": False})

    assert response.status_code == 200
    assert response.json()["update_check_enabled"] is False
    assert client.get("/api/settings").json()["update_check_enabled"] is False

    client.patch("/api/settings", json={"update_check_enabled": True})
    assert client.get("/api/settings").json()["update_check_enabled"] is True
