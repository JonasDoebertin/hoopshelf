import json
from uuid import uuid4

import pytest

from hoopshelf.ai.client import Suggestion
from hoopshelf.ai.suggestions import (
    InvalidSuggestion,
    PatternBusy,
    SuggestionNotFound,
    dismiss_pending_tags,
    set_category_state,
    set_tag_state,
    set_title_state,
    store_failure,
    store_suggestion,
)
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import STEP_KEYS, create_job
from hoopshelf.db.taxonomy import get_or_create_category, set_pattern_tags
from hoopshelf.ingest.library import FolderNameTaken, pattern_folder_name

pytestmark = pytest.mark.usefixtures("no_default_categories")


@pytest.fixture
def conn(conn_for_client):
    return conn_for_client


@pytest.fixture
def fox(uploaded):
    return uploaded("fox")


def row_of(conn, pattern_id):
    return conn.execute("SELECT * FROM patterns WHERE id = ?", (pattern_id,)).fetchone()


def ai_state(conn, pattern_id):
    raw = row_of(conn, pattern_id)["ai_state"]
    return None if raw is None else json.loads(raw)


def write_ai_state(conn, pattern_id, state):
    with transaction(conn):
        conn.execute(
            "UPDATE patterns SET ai_state = ? WHERE id = ?", (json.dumps(state), pattern_id)
        )


def store(conn, pattern_id, title=None, category=None, tags=()):
    with transaction(conn):
        store_suggestion(conn, pattern_id, Suggestion(title, category, tuple(tags)))


def category_names(conn):
    return sorted(row["name"] for row in conn.execute("SELECT name FROM categories"))


def tag_names(conn, pattern_id):
    return sorted(
        row["name"]
        for row in conn.execute(
            "SELECT tags.name FROM pattern_tags JOIN tags ON tags.id = pattern_tags.tag_id"
            " WHERE pattern_tags.pattern_id = ?",
            (pattern_id,),
        )
    )


def search_hits(conn, query):
    return [
        row["rowid"]
        for row in conn.execute(
            "SELECT rowid FROM pattern_search WHERE pattern_search MATCH ?", (query,)
        )
    ]


def states(conn, pattern_id, field):
    return [(item["value"], item["state"]) for item in ai_state(conn, pattern_id)[field]]


def test_a_suggestion_is_stored_pending(conn, fox):
    store(conn, fox, title="Fox in the forest", category="Animals", tags=["forest", "fox"])

    state = ai_state(conn, fox)
    assert state["status"] == "ready"
    assert state["error_code"] is None
    assert state["title"]["value"] == "Fox in the forest"
    assert state["title"]["state"] == "pending"
    assert state["category"]["value"] == "Animals"
    assert state["category"]["state"] == "pending"
    assert states(conn, fox, "tags") == [("forest", "pending"), ("fox", "pending")]


def test_values_equal_to_the_current_ones_are_dropped_without_regard_to_case(conn, fox):
    title = row_of(conn, fox)["title"]
    with transaction(conn):
        category_id, _ = get_or_create_category(conn, "Animals")
        conn.execute("UPDATE patterns SET category_id = ? WHERE id = ?", (category_id, fox))
        set_pattern_tags(conn, fox, ["Forest"])

    store(conn, fox, title=title.upper(), category="animals", tags=["FOREST", "fox"])

    state = ai_state(conn, fox)
    assert state["title"] is None
    assert state["category"] is None
    assert states(conn, fox, "tags") == [("fox", "pending")]


def test_values_are_stored_normalized_and_tags_once(conn, fox):
    store(
        conn,
        fox,
        title="  Herbstbla\u0308tter ",
        category="  Jahres   zeiten ",
        tags=["Blatt", "blatt", "  ", "Herbst"],
    )

    state = ai_state(conn, fox)
    assert state["title"]["value"] == "Herbstblätter"
    assert state["category"]["value"] == "Jahres zeiten"
    assert states(conn, fox, "tags") == [("Blatt", "pending"), ("Herbst", "pending")]


def test_values_that_a_user_could_not_enter_are_dropped(conn, fox):
    store(conn, fox, title="Fine", category="x" * 61, tags=["x" * 51, "ok"])

    state = ai_state(conn, fox)
    assert state["title"]["value"] == "Fine"
    assert state["category"] is None
    assert states(conn, fox, "tags") == [("ok", "pending")]


def test_a_failure_is_stored_with_its_code(conn, fox):
    with transaction(conn):
        store_failure(conn, fox, "unreachable")

    assert ai_state(conn, fox) == {
        "status": "failed",
        "error_code": "unreachable",
        "title": None,
        "category": None,
        "tags": [],
    }


def test_a_failure_after_suggestions_keeps_them_and_records_its_code(conn, paths, fox):
    store(conn, fox, title="Fox in the forest", category="Animals", tags=["Forest", "Red"])
    accept_title(conn, paths, fox)
    before = ai_state(conn, fox)

    with transaction(conn):
        store_failure(conn, fox, "unreachable")

    assert ai_state(conn, fox) == {**before, "error_code": "unreachable"}
    assert states(conn, fox, "tags") == [("Forest", "pending"), ("Red", "pending")]


def test_suggestions_after_a_failure_clear_its_code(conn, fox):
    store(conn, fox, title="Fox in the forest")
    with transaction(conn):
        store_failure(conn, fox, "timeout")

    store(conn, fox, title="Red fox")

    assert ai_state(conn, fox)["error_code"] is None


def test_accepting_the_title_renames_the_folder_and_undo_restores_both(conn, paths, fox):
    before = row_of(conn, fox)
    store(conn, fox, title="Fox in the forest")

    with transaction(conn):
        set_title_state(conn, paths, fox, "accepted")

    accepted = row_of(conn, fox)
    assert accepted["title"] == "Fox in the forest"
    assert accepted["folder_name"] == pattern_folder_name("Fox in the forest", fox)
    assert paths.pattern_dir(accepted["folder_name"]).is_dir()
    assert not paths.pattern_dir(before["folder_name"]).exists()
    assert ai_state(conn, fox)["title"]["state"] == "accepted"
    assert search_hits(conn, '"forest"') == [fox]

    with transaction(conn):
        set_title_state(conn, paths, fox, "pending")

    undone = row_of(conn, fox)
    assert undone["title"] == before["title"]
    assert undone["folder_name"] == before["folder_name"]
    assert paths.pattern_dir(before["folder_name"]).is_dir()
    assert not paths.pattern_dir(accepted["folder_name"]).exists()
    assert ai_state(conn, fox)["title"]["state"] == "pending"
    assert search_hits(conn, '"forest"') == []


def test_dismissing_the_title_changes_nothing_on_the_pattern(conn, paths, fox):
    before = row_of(conn, fox)
    store(conn, fox, title="Fox in the forest")

    with transaction(conn):
        set_title_state(conn, paths, fox, "dismissed")

    assert ai_state(conn, fox)["title"]["state"] == "dismissed"
    after = row_of(conn, fox)
    assert (after["title"], after["folder_name"]) == (before["title"], before["folder_name"])


def test_the_title_waits_for_an_active_job(conn, paths, fox):
    store(conn, fox, title="Fox in the forest")
    with transaction(conn):
        create_job(
            conn,
            job_id=uuid4().hex,
            kind="ingest",
            step_keys=[key for key in STEP_KEYS if key != "ai_suggestions"],
            done_step_keys=("uploading",),
            pattern_id=fox,
        )

    with pytest.raises(PatternBusy), transaction(conn):
        set_title_state(conn, paths, fox, "accepted")

    assert ai_state(conn, fox)["title"]["state"] == "pending"


def test_a_taken_folder_name_keeps_the_title(conn, paths, fox):
    store(conn, fox, title="Taken")
    before = row_of(conn, fox)
    paths.pattern_dir(pattern_folder_name("Taken", fox)).mkdir()

    with pytest.raises(FolderNameTaken) as raised, transaction(conn):
        set_title_state(conn, paths, fox, "accepted")

    assert raised.value.folder_name == pattern_folder_name("Taken", fox)
    assert dict(row_of(conn, fox)) == dict(before)


def test_a_failure_after_the_rename_moves_the_folder_back(conn, paths, fox, monkeypatch):
    store(conn, fox, title="Renamed")
    before = row_of(conn, fox)

    def fail(*args):
        raise RuntimeError("index unavailable")

    monkeypatch.setattr("hoopshelf.ai.suggestions.reindex_pattern", fail)

    with pytest.raises(RuntimeError), transaction(conn):
        set_title_state(conn, paths, fox, "accepted")

    assert dict(row_of(conn, fox)) == dict(before)
    assert paths.pattern_dir(before["folder_name"]).is_dir()
    assert not paths.pattern_dir(pattern_folder_name("Renamed", fox)).exists()


def test_a_stored_title_a_user_could_not_enter_is_refused(conn, paths, fox):
    write_ai_state(
        conn,
        fox,
        {
            "status": "ready",
            "error_code": None,
            "title": {"value": "x" * 201, "state": "pending", "previous": None},
            "category": None,
            "tags": [],
        },
    )
    before = row_of(conn, fox)

    with pytest.raises(InvalidSuggestion) as raised, transaction(conn):
        set_title_state(conn, paths, fox, "accepted")

    assert raised.value.field == "title"
    assert dict(row_of(conn, fox)) == dict(before)


def test_accepting_a_category_reuses_one_that_differs_only_in_case(conn, fox):
    with transaction(conn):
        seasons_id, _ = get_or_create_category(conn, "seasons")
    store(conn, fox, category="Seasons")

    with transaction(conn):
        set_category_state(conn, fox, "accepted")

    assert row_of(conn, fox)["category_id"] == seasons_id
    assert category_names(conn) == ["seasons"]

    with transaction(conn):
        set_category_state(conn, fox, "pending")

    assert row_of(conn, fox)["category_id"] is None
    assert category_names(conn) == ["seasons"]


def test_accepting_a_new_category_creates_it_and_undo_removes_it(conn, fox):
    with transaction(conn):
        animals_id, _ = get_or_create_category(conn, "Animals")
        conn.execute("UPDATE patterns SET category_id = ? WHERE id = ?", (animals_id, fox))
    store(conn, fox, category="Forest animals")

    with transaction(conn):
        set_category_state(conn, fox, "accepted")

    assert category_names(conn) == ["Animals", "Forest animals"]
    assert search_hits(conn, '"Forest"') == [fox]
    assert ai_state(conn, fox)["category"]["state"] == "accepted"

    with transaction(conn):
        set_category_state(conn, fox, "pending")

    assert row_of(conn, fox)["category_id"] == animals_id
    assert category_names(conn) == ["Animals"]
    assert search_hits(conn, '"Forest"') == []


def test_an_undone_new_category_stays_while_another_pattern_uses_it(conn, uploaded, fox):
    gnome = uploaded("christmas_gnome")
    store(conn, fox, category="Forest animals")
    with transaction(conn):
        set_category_state(conn, fox, "accepted")
        forest_id = row_of(conn, fox)["category_id"]
        conn.execute("UPDATE patterns SET category_id = ? WHERE id = ?", (forest_id, gnome))

    with transaction(conn):
        set_category_state(conn, fox, "pending")

    assert category_names(conn) == ["Forest animals"]
    assert row_of(conn, gnome)["category_id"] == forest_id


def test_accepting_a_tag_adds_it_and_updates_the_search_index(conn, fox):
    with transaction(conn):
        set_pattern_tags(conn, fox, ["Animals"])
    store(conn, fox, tags=["Forest", "Autumn"])

    with transaction(conn):
        set_tag_state(conn, fox, "forest", "accepted")

    assert tag_names(conn, fox) == ["Animals", "Forest"]
    assert search_hits(conn, '"Forest"') == [fox]
    assert states(conn, fox, "tags") == [("Forest", "accepted"), ("Autumn", "pending")]

    with transaction(conn):
        set_tag_state(conn, fox, "Forest", "pending")

    assert tag_names(conn, fox) == ["Animals"]
    assert search_hits(conn, '"Forest"') == []


def test_undoing_a_tag_the_pattern_had_already_keeps_it(conn, fox):
    store(conn, fox, tags=["Forest"])
    with transaction(conn):
        set_pattern_tags(conn, fox, ["forest"])
        set_tag_state(conn, fox, "Forest", "accepted")
        set_tag_state(conn, fox, "Forest", "pending")

    assert tag_names(conn, fox) == ["forest"]


def test_dismiss_all_leaves_accepted_tags_accepted(conn, fox):
    store(conn, fox, tags=["Forest", "Autumn", "Leaf"])
    with transaction(conn):
        set_tag_state(conn, fox, "Forest", "accepted")

    with transaction(conn):
        dismiss_pending_tags(conn, fox)

    assert states(conn, fox, "tags") == [
        ("Forest", "accepted"),
        ("Autumn", "dismissed"),
        ("Leaf", "dismissed"),
    ]
    assert tag_names(conn, fox) == ["Forest"]


@pytest.mark.parametrize(
    "change",
    [
        lambda conn, paths, pattern_id: set_title_state(conn, paths, pattern_id, "accepted"),
        lambda conn, paths, pattern_id: set_category_state(conn, pattern_id, "accepted"),
        lambda conn, paths, pattern_id: set_tag_state(conn, pattern_id, "Autumn", "accepted"),
        lambda conn, paths, pattern_id: dismiss_pending_tags(conn, pattern_id),
    ],
)
def test_nothing_stored_is_not_found(conn, paths, fox, change):
    with pytest.raises(SuggestionNotFound), transaction(conn):
        change(conn, paths, fox)


def test_a_failure_has_no_suggestions_to_accept(conn, paths, fox):
    with transaction(conn):
        store_failure(conn, fox, "timeout")

    with pytest.raises(SuggestionNotFound), transaction(conn):
        set_title_state(conn, paths, fox, "accepted")


def test_an_unknown_tag_is_not_found(conn, fox):
    store(conn, fox, tags=["Forest"])

    with pytest.raises(SuggestionNotFound), transaction(conn):
        set_tag_state(conn, fox, "Autumn", "accepted")


def accept_title(conn, paths, pattern_id):
    with transaction(conn):
        set_title_state(conn, paths, pattern_id, "accepted")


def rename_by_hand(conn, paths, pattern_id, title):
    old_folder_name = row_of(conn, pattern_id)["folder_name"]
    new_folder_name = pattern_folder_name(title, pattern_id)
    paths.pattern_dir(old_folder_name).rename(paths.pattern_dir(new_folder_name))
    with transaction(conn):
        conn.execute(
            "UPDATE patterns SET title = ?, folder_name = ? WHERE id = ?",
            (title, new_folder_name, pattern_id),
        )


@pytest.mark.parametrize("state", ["pending", "dismissed"])
def test_leaving_an_accepted_title_keeps_a_later_edit(conn, paths, fox, state):
    store(conn, fox, title="Fox in the forest")
    accept_title(conn, paths, fox)
    rename_by_hand(conn, paths, fox, "Red fox")

    with transaction(conn):
        set_title_state(conn, paths, fox, state)

    pattern = row_of(conn, fox)
    assert pattern["title"] == "Red fox"
    assert paths.pattern_dir(pattern["folder_name"]).is_dir()
    assert ai_state(conn, fox)["title"] == {
        "value": "Fox in the forest",
        "state": state,
        "previous": None,
    }


def test_a_title_edited_only_in_case_after_accepting_is_kept(conn, paths, fox):
    store(conn, fox, title="Fox in the forest")
    accept_title(conn, paths, fox)
    rename_by_hand(conn, paths, fox, "Fox In The Forest")

    with transaction(conn):
        set_title_state(conn, paths, fox, "pending")

    assert row_of(conn, fox)["title"] == "Fox In The Forest"


def test_dismissing_an_accepted_title_restores_the_previous_one(conn, paths, fox):
    before = row_of(conn, fox)
    store(conn, fox, title="Fox in the forest")
    accept_title(conn, paths, fox)

    with transaction(conn):
        set_title_state(conn, paths, fox, "dismissed")

    undone = row_of(conn, fox)
    assert (undone["title"], undone["folder_name"]) == (before["title"], before["folder_name"])
    assert ai_state(conn, fox)["title"]["state"] == "dismissed"


def test_undoing_the_title_waits_for_an_active_job(conn, paths, fox):
    store(conn, fox, title="Fox in the forest")
    accept_title(conn, paths, fox)
    with transaction(conn):
        create_job(
            conn,
            job_id=uuid4().hex,
            kind="ingest",
            step_keys=[key for key in STEP_KEYS if key != "ai_suggestions"],
            done_step_keys=("uploading",),
            pattern_id=fox,
        )

    with pytest.raises(PatternBusy), transaction(conn):
        set_title_state(conn, paths, fox, "pending")

    assert row_of(conn, fox)["title"] == "Fox in the forest"
    assert ai_state(conn, fox)["title"]["state"] == "accepted"


def test_undoing_the_title_keeps_it_when_the_old_folder_name_is_taken(conn, paths, fox):
    before = row_of(conn, fox)
    store(conn, fox, title="Fox in the forest")
    accept_title(conn, paths, fox)
    paths.pattern_dir(before["folder_name"]).mkdir()

    with pytest.raises(FolderNameTaken), transaction(conn):
        set_title_state(conn, paths, fox, "pending")

    assert row_of(conn, fox)["title"] == "Fox in the forest"
    assert ai_state(conn, fox)["title"]["state"] == "accepted"


@pytest.mark.parametrize("state", ["pending", "dismissed"])
def test_leaving_an_accepted_category_keeps_a_later_choice(conn, fox, state):
    store(conn, fox, category="Forest animals")
    with transaction(conn):
        set_category_state(conn, fox, "accepted")
        birds_id, _ = get_or_create_category(conn, "Birds")
        conn.execute("UPDATE patterns SET category_id = ? WHERE id = ?", (birds_id, fox))

    with transaction(conn):
        set_category_state(conn, fox, state)

    assert row_of(conn, fox)["category_id"] == birds_id
    assert category_names(conn) == ["Birds", "Forest animals"]
    assert ai_state(conn, fox)["category"]["state"] == state


def test_dismissing_an_accepted_category_restores_the_previous_one(conn, fox):
    store(conn, fox, category="Forest animals")
    with transaction(conn):
        set_category_state(conn, fox, "accepted")

    with transaction(conn):
        set_category_state(conn, fox, "dismissed")

    assert row_of(conn, fox)["category_id"] is None
    assert category_names(conn) == []


def test_undoing_a_tag_the_user_removed_meanwhile_leaves_the_tags_alone(conn, fox):
    store(conn, fox, tags=["Forest"])
    with transaction(conn):
        set_tag_state(conn, fox, "Forest", "accepted")
        set_pattern_tags(conn, fox, ["Autumn"])

    with transaction(conn):
        set_tag_state(conn, fox, "Forest", "pending")

    assert tag_names(conn, fox) == ["Autumn"]


def test_storing_for_a_deleted_pattern_does_nothing(conn, fox):
    with transaction(conn):
        conn.execute("DELETE FROM patterns WHERE id = ?", (fox,))

    with transaction(conn):
        store_suggestion(conn, fox, Suggestion("Fox in the forest", "Animals", ("fox",)))
        store_failure(conn, fox, "timeout")

    assert row_of(conn, fox) is None


def test_invisible_characters_from_the_ai_are_removed(conn, fox):
    store(
        conn,
        fox,
        title="Fox\nin the\u200b forest\u202e",
        category="Forest\tanimals",
        tags=["fo\u200bx", "\u200b", "leaf\x07"],
    )

    state = ai_state(conn, fox)
    assert state["title"]["value"] == "Fox in the forest"
    assert state["category"]["value"] == "Forest animals"
    assert states(conn, fox, "tags") == [("fox", "pending"), ("leaf", "pending")]


def test_dismiss_all_without_tag_suggestions_is_not_found(conn, fox):
    store(conn, fox, title="Fox in the forest")

    with pytest.raises(SuggestionNotFound), transaction(conn):
        dismiss_pending_tags(conn, fox)
