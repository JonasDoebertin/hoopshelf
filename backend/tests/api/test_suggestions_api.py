import json
from contextlib import contextmanager
from uuid import uuid4

import pytest

from hoopshelf.ai.client import Suggestion
from hoopshelf.ai.suggestions import store_failure, store_suggestion
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import STEP_KEYS, create_job
from hoopshelf.ingest.library import pattern_folder_name


@pytest.fixture
def fox(uploaded):
    return uploaded("fox")


@pytest.fixture
def suggested(conn_for_client, fox):
    with transaction(conn_for_client):
        store_suggestion(
            conn_for_client,
            fox,
            Suggestion("Fox in the forest", "Forest animals", ("Forest", "Autumn")),
        )
    return fox


def assert_error(response, status_code, code):
    assert response.status_code == status_code, response.json()
    assert response.json()["error"]["code"] == code


def assert_complete_detail(client, response, pattern_id):
    assert response.status_code == 200, response.json()
    assert response.json() == client.get(f"/api/patterns/{pattern_id}").json()


def row_of(conn, pattern_id):
    return conn.execute("SELECT * FROM patterns WHERE id = ?", (pattern_id,)).fetchone()


def test_a_pattern_without_suggestions_has_no_ai_object(client, fox):
    assert client.get(f"/api/patterns/{fox}").json()["ai"] is None


def test_the_detail_carries_the_suggestions(client, suggested):
    assert client.get(f"/api/patterns/{suggested}").json()["ai"] == {
        "status": "ready",
        "error_code": None,
        "title": {"value": "Fox in the forest", "state": "pending"},
        "category": {"value": "Forest animals", "state": "pending"},
        "tags": [
            {"value": "Forest", "state": "pending"},
            {"value": "Autumn", "state": "pending"},
        ],
    }


def test_the_detail_carries_a_failure(client, conn_for_client, fox):
    with transaction(conn_for_client):
        store_failure(conn_for_client, fox, "timeout")

    assert client.get(f"/api/patterns/{fox}").json()["ai"] == {
        "status": "failed",
        "error_code": "timeout",
        "title": None,
        "category": None,
        "tags": [],
    }


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("title", {"state": "accepted"}),
        ("title", {"state": "dismissed"}),
        ("category", {"state": "accepted"}),
        ("category", {"state": "dismissed"}),
        ("tags", {"tag": "Forest", "state": "accepted"}),
        ("tags", {"tag": "Forest", "state": "dismissed"}),
        ("tags", {"state": "dismissed"}),
    ],
)
def test_every_route_answers_with_the_complete_pattern(client, suggested, path, body):
    response = client.put(f"/api/patterns/{suggested}/suggestions/{path}", json=body)

    assert_complete_detail(client, response, suggested)


def test_accepting_and_undoing_the_title(client, conn_for_client, paths, suggested):
    before = row_of(conn_for_client, suggested)

    accepted = client.put(
        f"/api/patterns/{suggested}/suggestions/title", json={"state": "accepted"}
    )

    assert accepted.json()["title"] == "Fox in the forest"
    assert accepted.json()["ai"]["title"]["state"] == "accepted"
    assert paths.pattern_dir(pattern_folder_name("Fox in the forest", suggested)).is_dir()

    undone = client.put(f"/api/patterns/{suggested}/suggestions/title", json={"state": "pending"})

    assert undone.json()["title"] == before["title"]
    assert undone.json()["ai"]["title"]["state"] == "pending"
    assert paths.pattern_dir(before["folder_name"]).is_dir()


def test_accepting_the_category_and_a_tag(client, suggested):
    category = client.put(
        f"/api/patterns/{suggested}/suggestions/category", json={"state": "accepted"}
    )
    tag = client.put(
        f"/api/patterns/{suggested}/suggestions/tags", json={"tag": "forest", "state": "accepted"}
    )

    assert category.json()["category"]["name"] == "Forest animals"
    assert tag.json()["tags"] == ["Forest"]
    assert tag.json()["ai"]["tags"] == [
        {"value": "Forest", "state": "accepted"},
        {"value": "Autumn", "state": "pending"},
    ]


@pytest.mark.parametrize("tag", ["Fall/Autumn", "..", "50%"])
def test_a_tag_travels_in_the_body_whatever_it_holds(client, conn_for_client, fox, tag):
    with transaction(conn_for_client):
        store_suggestion(conn_for_client, fox, Suggestion(None, None, (tag,)))

    response = client.put(
        f"/api/patterns/{fox}/suggestions/tags", json={"tag": tag, "state": "accepted"}
    )

    assert response.status_code == 200, response.json()
    assert response.json()["tags"] == [tag]


def test_the_tag_is_no_longer_part_of_the_path(client, suggested):
    response = client.put(
        f"/api/patterns/{suggested}/suggestions/tags/Forest", json={"state": "accepted"}
    )

    assert response.status_code == 404


def test_dismiss_all_leaves_accepted_tags_accepted(client, suggested):
    client.put(
        f"/api/patterns/{suggested}/suggestions/tags", json={"tag": "Forest", "state": "accepted"}
    )

    response = client.put(
        f"/api/patterns/{suggested}/suggestions/tags", json={"state": "dismissed"}
    )

    assert response.json()["ai"]["tags"] == [
        {"value": "Forest", "state": "accepted"},
        {"value": "Autumn", "state": "dismissed"},
    ]
    assert response.json()["tags"] == ["Forest"]


def test_dismiss_all_takes_only_dismissed(client, suggested):
    response = client.put(f"/api/patterns/{suggested}/suggestions/tags", json={"state": "accepted"})

    assert_error(response, 422, "invalid_request")


@pytest.mark.parametrize("body", [{"state": "maybe"}, {}, {"state": "accepted", "value": "x"}])
def test_an_unknown_state_is_rejected(client, suggested, body):
    response = client.put(f"/api/patterns/{suggested}/suggestions/title", json=body)

    assert_error(response, 422, "invalid_request")


DISMISSALS = [
    ("title", {"state": "dismissed"}),
    ("category", {"state": "dismissed"}),
    ("tags", {"tag": "Forest", "state": "dismissed"}),
    ("tags", {"state": "dismissed"}),
]


@pytest.mark.parametrize(("path", "body"), DISMISSALS)
def test_a_missing_suggestion_is_not_found(client, fox, path, body):
    response = client.put(f"/api/patterns/{fox}/suggestions/{path}", json=body)

    assert_error(response, 404, "suggestion_not_found")


def test_an_unknown_tag_suggestion_is_not_found(client, suggested):
    response = client.put(
        f"/api/patterns/{suggested}/suggestions/tags", json={"tag": "Winter", "state": "accepted"}
    )

    assert_error(response, 404, "suggestion_not_found")


@pytest.mark.parametrize(("path", "body"), DISMISSALS)
def test_an_unknown_pattern_is_not_found(client, path, body):
    response = client.put(f"/api/patterns/999/suggestions/{path}", json=body)

    assert_error(response, 404, "pattern_not_found")


def test_the_title_waits_for_an_active_job(client, conn_for_client, suggested):
    with transaction(conn_for_client):
        create_job(
            conn_for_client,
            job_id=uuid4().hex,
            kind="ingest",
            step_keys=[key for key in STEP_KEYS if key != "ai_suggestions"],
            done_step_keys=("uploading",),
            pattern_id=suggested,
        )

    title = client.put(f"/api/patterns/{suggested}/suggestions/title", json={"state": "accepted"})
    tag = client.put(
        f"/api/patterns/{suggested}/suggestions/tags", json={"tag": "Forest", "state": "accepted"}
    )

    assert_error(title, 409, "pattern_busy")
    assert tag.status_code == 200


def test_the_title_names_a_missing_folder(client, conn_for_client, paths, suggested):
    folder_name = row_of(conn_for_client, suggested)["folder_name"]
    paths.pattern_dir(folder_name).rename(paths.library_dir / "elsewhere")

    title = client.put(f"/api/patterns/{suggested}/suggestions/title", json={"state": "accepted"})

    assert_error(title, 409, "pattern_folder_missing")
    assert row_of(conn_for_client, suggested)["folder_name"] == folder_name


def test_a_taken_folder_name_is_a_conflict(client, paths, suggested):
    folder_name = pattern_folder_name("Fox in the forest", suggested)
    paths.pattern_dir(folder_name).mkdir()

    response = client.put(
        f"/api/patterns/{suggested}/suggestions/title", json={"state": "accepted"}
    )

    assert_error(response, 409, "folder_exists")
    assert response.json()["error"]["params"] == {"folder_name": folder_name}


def test_a_failed_commit_moves_the_folder_back(
    client, conn_for_client, paths, suggested, monkeypatch
):
    before = row_of(conn_for_client, suggested)

    @contextmanager
    def failing_commit(conn):
        with transaction(conn):
            yield conn
            raise RuntimeError("commit failed")

    monkeypatch.setattr("hoopshelf.api.suggestions.transaction", failing_commit)

    with pytest.raises(RuntimeError):
        client.put(f"/api/patterns/{suggested}/suggestions/title", json={"state": "accepted"})

    assert dict(row_of(conn_for_client, suggested)) == dict(before)
    assert paths.pattern_dir(before["folder_name"]).is_dir()
    assert not paths.pattern_dir(pattern_folder_name("Fox in the forest", suggested)).exists()


@pytest.mark.parametrize(
    ("field", "item", "path"),
    [
        ("title", {"value": "x" * 201, "state": "pending", "previous": None}, "title"),
        ("category", {"value": "x" * 61, "state": "pending", "previous": None}, "category"),
    ],
)
def test_a_stored_value_a_user_could_not_enter_is_rejected(
    client, conn_for_client, fox, field, item, path
):
    state = {"status": "ready", "error_code": None, "title": None, "category": None, "tags": []}
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE patterns SET ai_state = ? WHERE id = ?",
            (json.dumps({**state, field: item}), fox),
        )
    before = row_of(conn_for_client, fox)

    response = client.put(f"/api/patterns/{fox}/suggestions/{path}", json={"state": "accepted"})

    assert_error(response, 422, "invalid_request")
    assert response.json()["error"]["params"]["fields"][0]["location"] == ["suggestion", field]
    assert dict(row_of(conn_for_client, fox)) == dict(before)


def test_undo_after_an_edit_in_the_editor_keeps_the_edit(client, suggested):
    url = f"/api/patterns/{suggested}/suggestions"
    client.put(f"{url}/title", json={"state": "accepted"})
    client.put(f"{url}/category", json={"state": "accepted"})
    birds = client.post("/api/categories", json={"name": "Birds"}).json()["id"]
    client.patch(f"/api/patterns/{suggested}", json={"title": "Red fox", "category_id": birds})

    client.put(f"{url}/title", json={"state": "pending"})
    response = client.put(f"{url}/category", json={"state": "pending"})

    assert response.json()["title"] == "Red fox"
    assert response.json()["category"] == {"id": birds, "name": "Birds"}
    assert response.json()["ai"]["title"]["state"] == "pending"
    assert response.json()["ai"]["category"]["state"] == "pending"


def test_dismiss_all_after_a_failure_is_not_found(client, conn_for_client, fox):
    with transaction(conn_for_client):
        store_failure(conn_for_client, fox, "timeout")

    response = client.put(f"/api/patterns/{fox}/suggestions/tags", json={"state": "dismissed"})

    assert_error(response, 404, "suggestion_not_found")
