import json
from contextlib import closing
from itertools import combinations
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hoopshelf.ai.client import Suggestion
from hoopshelf.ai.suggestions import store_suggestion
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.default_categories import DEFAULT_CATEGORIES
from hoopshelf.db.migrate import migrate
from hoopshelf.db.taxonomy import get_or_create_category
from hoopshelf.main import create_app

FRONTEND_CATALOGS = Path(__file__).parents[3] / "frontend" / "src" / "lib" / "i18n"
ENGLISH_NAMES = [
    "Appliqué",
    "Filled designs",
    "Fonts",
    "Freestanding lace",
    "In the hoop (ITH)",
    "Line art",
    "Patterns & frames",
    "Special techniques",
]
GERMAN_NAMES = [
    "Applikation",
    "Freistehende Spitze",
    "ITH",
    "Line Art",
    "Muster & Rahmen",
    "Schriften",
    "Spezialtechnik",
    "Vollstick",
]


def category_names(client):
    return [category["name"] for category in client.get("/api/categories").json()["categories"]]


def id_of(client, name):
    categories = client.get("/api/categories").json()["categories"]
    return next(category["id"] for category in categories if category["name"] == name)


def switch_language(client, code):
    response = client.patch("/api/settings", json={"language": code})
    assert response.status_code == 200, response.json()


def restarted(config):
    return TestClient(create_app(config, start_worker=False), headers={"X-Hoopshelf-Request": "1"})


def found(client, query):
    return [item["id"] for item in client.get("/api/patterns", params={"q": query}).json()["items"]]


@pytest.fixture
def fox_in_fonts(client, uploaded):
    fox = uploaded("fox")
    client.patch(f"/api/patterns/{fox}", json={"category_id": id_of(client, "Fonts")})
    return fox


def test_a_new_library_has_the_default_categories(client):
    assert category_names(client) == ENGLISH_NAMES


def test_the_names_follow_the_language_and_keep_their_ids(client):
    fonts = id_of(client, "Fonts")

    switch_language(client, "de")

    assert category_names(client) == GERMAN_NAMES
    assert id_of(client, "Schriften") == fonts

    switch_language(client, "en")

    assert category_names(client) == ENGLISH_NAMES


def test_an_unknown_language_gets_the_english_names(client):
    switch_language(client, "de")

    switch_language(client, "fr")

    assert category_names(client) == ENGLISH_NAMES


def test_patterns_show_and_are_found_by_the_name_in_the_new_language(client, fox_in_fonts):
    switch_language(client, "de")

    assert client.get(f"/api/patterns/{fox_in_fonts}").json()["category"]["name"] == "Schriften"
    assert found(client, "Schriften") == [fox_in_fonts]
    assert found(client, "Fonts") == []


def test_a_renamed_default_keeps_its_name_in_every_language(client):
    client.patch(f"/api/categories/{id_of(client, 'Fonts')}", json={"name": "Letters"})

    switch_language(client, "de")

    assert "Letters" in category_names(client)
    assert "Schriften" not in category_names(client)


def test_saving_the_name_unchanged_keeps_a_default_translated(client):
    client.patch(f"/api/categories/{id_of(client, 'Fonts')}", json={"name": " Fonts "})

    switch_language(client, "de")

    assert "Schriften" in category_names(client)


def test_a_category_someone_created_is_never_translated(client):
    client.post("/api/categories", json={"name": "Seasons"})

    switch_language(client, "de")

    assert "Seasons" in category_names(client)


def test_creating_a_default_by_its_name_in_another_language_gives_the_default(client):
    response = client.post("/api/categories", json={"name": "schriften"})

    assert response.status_code == 200
    assert response.json()["name"] == "Fonts"
    assert category_names(client) == ENGLISH_NAMES


def test_no_category_can_take_the_name_a_default_has_in_another_language(client):
    seasons = client.post("/api/categories", json={"name": "Seasons"}).json()["id"]

    response = client.patch(f"/api/categories/{seasons}", json={"name": "Schriften"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "category_exists"


def test_a_translation_that_is_taken_leaves_the_default_as_it_is(client, conn_for_client):
    with transaction(conn_for_client):
        conn_for_client.execute("INSERT INTO categories (name) VALUES ('Schriften')")

    switch_language(client, "de")

    assert category_names(client) == sorted([*GERMAN_NAMES, "Fonts"])


def test_deleted_defaults_stay_deleted_after_a_restart(client, config):
    client.delete(f"/api/categories/{id_of(client, 'Fonts')}")

    with restarted(config) as again:
        assert "Fonts" not in category_names(again)

    for name in category_names(client):
        client.delete(f"/api/categories/{id_of(client, name)}")

    with restarted(config) as again:
        assert category_names(again) == []


def test_a_library_that_had_categories_before_the_update_is_left_alone(config):
    with closing(connect(config.data_dir / "hoopshelf.db")) as conn:
        migrate(conn)
        with transaction(conn):
            seasons, _ = get_or_create_category(conn, "Seasons")

    with restarted(config) as client:
        assert category_names(client) == ["Seasons"]
        client.delete(f"/api/categories/{seasons}")

    with restarted(config) as client:
        assert category_names(client) == []


def missing_defaults(client):
    return client.get("/api/categories").json()["missing_defaults"]


def test_a_new_library_misses_no_default(client):
    assert missing_defaults(client) == []


def test_deleted_defaults_can_be_brought_back(client):
    for name in ("Line art", "Fonts"):
        client.delete(f"/api/categories/{id_of(client, name)}")

    assert missing_defaults(client) == ["Fonts", "Line art"]

    response = client.post("/api/categories/defaults")

    assert response.status_code == 200
    assert [category["name"] for category in response.json()["categories"]] == ENGLISH_NAMES
    assert response.json()["missing_defaults"] == []

    switch_language(client, "de")

    assert category_names(client) == GERMAN_NAMES


def test_missing_defaults_are_named_and_added_in_the_app_language(client):
    client.delete(f"/api/categories/{id_of(client, 'Fonts')}")
    switch_language(client, "de")

    assert missing_defaults(client) == ["Schriften"]

    client.post("/api/categories/defaults")

    assert category_names(client) == GERMAN_NAMES


@pytest.mark.usefixtures("no_default_categories")
def test_a_category_of_the_same_name_in_any_language_stands_in_for_a_default(client):
    client.post("/api/categories", json={"name": "schriften"})

    assert missing_defaults(client) == [name for name in ENGLISH_NAMES if name != "Fonts"]

    client.post("/api/categories/defaults")

    assert "Fonts" not in category_names(client)
    assert len(category_names(client)) == len(ENGLISH_NAMES)


def test_adding_defaults_twice_changes_nothing(client):
    client.delete(f"/api/categories/{id_of(client, 'Fonts')}")

    client.post("/api/categories/defaults")
    response = client.post("/api/categories/defaults")

    assert response.status_code == 200
    assert category_names(client) == ENGLISH_NAMES


def test_a_library_in_german_starts_with_german_names(config):
    with closing(connect(config.data_dir / "hoopshelf.db")) as conn:
        migrate(conn)
        with transaction(conn):
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('language', ?)", (json.dumps("de"),)
            )

    with restarted(config) as client:
        assert category_names(client) == GERMAN_NAMES


def test_an_update_that_corrects_a_name_reaches_the_library(client, config, conn_for_client):
    with transaction(conn_for_client):
        conn_for_client.execute("UPDATE categories SET name = 'Fnts' WHERE default_key = 'fonts'")

    with restarted(config) as again:
        assert category_names(again) == ENGLISH_NAMES


def test_a_default_this_version_does_not_know_keeps_its_name(client, conn_for_client):
    with transaction(conn_for_client):
        conn_for_client.execute(
            "INSERT INTO categories (name, default_key) VALUES ('From the future', 'future')"
        )

    switch_language(client, "de")

    assert "From the future" in category_names(client)


def test_a_suggested_default_goes_by_its_name_in_the_app_language(
    client, conn_for_client, uploaded
):
    fox = uploaded("fox")
    with transaction(conn_for_client):
        store_suggestion(conn_for_client, fox, Suggestion(None, "Schriften", ()))

    def suggested():
        return client.get(f"/api/patterns/{fox}").json()["ai"]["category"]["value"]

    assert suggested() == "Fonts"

    switch_language(client, "de")

    assert suggested() == "Schriften"


def test_a_suggestion_of_the_current_category_in_another_language_is_left_out(
    client, conn_for_client, fox_in_fonts
):
    with transaction(conn_for_client):
        store_suggestion(conn_for_client, fox_in_fonts, Suggestion(None, "Schriften", ()))

    assert client.get(f"/api/patterns/{fox_in_fonts}").json()["ai"]["category"] is None


def test_undoing_an_accepted_suggestion_keeps_the_default(client, conn_for_client, uploaded):
    fox = uploaded("fox")
    with transaction(conn_for_client):
        store_suggestion(conn_for_client, fox, Suggestion(None, "Schriften", ()))
    path = f"/api/patterns/{fox}/suggestions/category"

    accepted = client.put(path, json={"state": "accepted"}).json()
    undone = client.put(path, json={"state": "pending"}).json()

    assert accepted["category"]["name"] == "Fonts"
    assert undone["category"] is None
    assert category_names(client) == ENGLISH_NAMES


def test_every_language_of_the_app_names_every_default():
    languages = {catalog.stem for catalog in FRONTEND_CATALOGS.glob("*.json")}

    assert languages
    for category in DEFAULT_CATEGORIES.values():
        assert set(category.names) == languages


def test_no_two_defaults_share_a_name_in_any_language():
    names = [
        {name.casefold() for name in category.names.values()}
        for category in DEFAULT_CATEGORIES.values()
    ]

    assert all(first.isdisjoint(second) for first, second in combinations(names, 2))
