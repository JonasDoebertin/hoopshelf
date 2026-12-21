import hoopshelf
from hoopshelf.db.connection import transaction
from hoopshelf.settings.store import save_settings


def test_session_is_open_with_default_language(client):
    response = client.get("/api/session")
    assert response.status_code == 200
    assert response.json() == {
        "password_required": False,
        "signed_in": True,
        "password_source": None,
        "language": "en",
        "version": hoopshelf.__version__,
    }


def test_session_needs_no_request_header(bare_client):
    assert bare_client.get("/api/session").status_code == 200


def test_session_reports_the_stored_language(client, conn_for_client):
    with transaction(conn_for_client):
        save_settings(conn_for_client, {"language": "de"})
    assert client.get("/api/session").json()["language"] == "de"
