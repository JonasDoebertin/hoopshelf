import pytest

from hoopshelf.db.connection import transaction
from hoopshelf.db.taxonomy import delete_unused_tags, set_pattern_tags
from hoopshelf.search.index import reindex_pattern
from tests.builders.rows import add_pattern

pytestmark = pytest.mark.usefixtures("no_default_categories")


def make_pattern_in_category(conn, category_id):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        conn.execute("UPDATE patterns SET category_id = ? WHERE id = ?", (category_id, pattern_id))
        reindex_pattern(conn, pattern_id)
    return pattern_id


def search_hits(conn, term):
    return [
        row["rowid"]
        for row in conn.execute(
            "SELECT rowid FROM pattern_search WHERE pattern_search MATCH ?", (f'"{term}"',)
        )
    ]


def category_of(conn, pattern_id):
    return conn.execute("SELECT category_id FROM patterns WHERE id = ?", (pattern_id,)).fetchone()[
        0
    ]


def tag_names(conn):
    return sorted(row["name"] for row in conn.execute("SELECT name FROM tags"))


def test_same_name_without_regard_to_case_is_one_category(client):
    first = client.post("/api/categories", json={"name": "Kids"})
    second = client.post("/api/categories", json={"name": "kids"})

    assert (first.status_code, second.status_code) == (201, 200)
    assert (
        second.json()
        == first.json()
        == {"id": first.json()["id"], "name": "Kids", "pattern_count": 0}
    )
    assert len(client.get("/api/categories").json()["categories"]) == 1


def test_non_ascii_names_match_without_regard_to_case(client):
    client.post("/api/categories", json={"name": "Ärmel"})

    again = client.post("/api/categories", json={"name": "ärmel"})

    assert again.status_code == 200
    assert again.json()["name"] == "Ärmel"


def test_names_are_trimmed_and_inner_whitespace_collapsed(client):
    response = client.post("/api/categories", json={"name": "  Baby \t  Gifts "})

    assert response.json()["name"] == "Baby Gifts"


def test_categories_are_listed_by_name_with_pattern_counts(client, conn_for_client):
    kids = client.post("/api/categories", json={"name": "Kids"}).json()["id"]
    client.post("/api/categories", json={"name": "Ärmel"})
    client.post("/api/categories", json={"name": "fonts"})
    client.post("/api/categories", json={"name": "Animals"})
    client.post("/api/categories", json={"name": "Bags"})
    make_pattern_in_category(conn_for_client, kids)
    make_pattern_in_category(conn_for_client, kids)

    categories = client.get("/api/categories").json()["categories"]

    assert [(c["name"], c["pattern_count"]) for c in categories] == [
        ("Animals", 0),
        ("Ärmel", 0),
        ("Bags", 0),
        ("fonts", 0),
        ("Kids", 2),
    ]


def test_renaming_to_an_existing_name_is_a_conflict(client):
    kids = client.post("/api/categories", json={"name": "Kids"}).json()["id"]
    client.post("/api/categories", json={"name": "Fonts"})

    response = client.patch(f"/api/categories/{kids}", json={"name": "fonts"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "category_exists"


def test_renaming_only_the_case_is_allowed(client):
    kids = client.post("/api/categories", json={"name": "Kids"}).json()["id"]

    response = client.patch(f"/api/categories/{kids}", json={"name": "KIDS"})

    assert response.status_code == 200
    assert response.json()["name"] == "KIDS"


def test_renaming_makes_the_new_name_searchable(client, conn_for_client):
    kids = client.post("/api/categories", json={"name": "Kids"}).json()["id"]
    pattern_id = make_pattern_in_category(conn_for_client, kids)
    assert search_hits(conn_for_client, "Kids") == [pattern_id]

    client.patch(f"/api/categories/{kids}", json={"name": "Toddlers"})

    assert search_hits(conn_for_client, "Toddlers") == [pattern_id]
    assert search_hits(conn_for_client, "Kids") == []


def test_deleting_a_category_keeps_its_patterns_uncategorized(client, conn_for_client):
    kids = client.post("/api/categories", json={"name": "Kids"}).json()["id"]
    pattern_id = make_pattern_in_category(conn_for_client, kids)

    response = client.delete(f"/api/categories/{kids}")

    assert response.status_code == 204
    assert category_of(conn_for_client, pattern_id) is None
    assert search_hits(conn_for_client, "Kids") == []
    assert client.get("/api/categories").json()["categories"] == []


@pytest.mark.parametrize("method", ["patch", "delete"])
def test_unknown_category_is_not_found(client, method):
    kwargs = {"json": {"name": "Kids"}} if method == "patch" else {}

    response = getattr(client, method)("/api/categories/999", **kwargs)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "category_not_found"


@pytest.mark.parametrize("name", ["x" * 61, "", "   ", "\n\t"])
def test_invalid_category_names_are_rejected(client, name):
    response = client.post("/api/categories", json={"name": name})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_a_name_of_the_longest_allowed_length_is_accepted(client):
    assert client.post("/api/categories", json={"name": "x" * 60}).status_code == 201


def test_rename_validates_the_name(client):
    kids = client.post("/api/categories", json={"name": "Kids"}).json()["id"]

    response = client.patch(f"/api/categories/{kids}", json={"name": "y" * 61})

    assert response.status_code == 422


def test_repeated_and_empty_tag_names_are_stored_once(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        set_pattern_tags(conn, pattern_id, [" Baby ", "baby", "gift", ""])

    assert tag_names(conn) == ["Baby", "gift"]


def test_an_existing_tag_keeps_its_stored_spelling(conn):
    with transaction(conn):
        first, second = add_pattern(conn), add_pattern(conn)
        set_pattern_tags(conn, first, ["Ärmel"])
        set_pattern_tags(conn, second, ["ärmel"])

    assert tag_names(conn) == ["Ärmel"]


def test_removing_the_last_use_of_a_tag_deletes_it(conn):
    with transaction(conn):
        first, second = add_pattern(conn), add_pattern(conn)
        set_pattern_tags(conn, first, ["baby", "gift"])
        set_pattern_tags(conn, second, ["baby"])

        set_pattern_tags(conn, first, ["baby"])

    assert tag_names(conn) == ["baby"]


def test_unused_tags_can_be_cleaned_up_on_their_own(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        set_pattern_tags(conn, pattern_id, ["baby"])
        conn.execute("DELETE FROM patterns WHERE id = ?", (pattern_id,))

        delete_unused_tags(conn)

    assert tag_names(conn) == []


def test_tag_suggestions_match_the_prefix_and_rank_by_use(client, conn_for_client):
    with transaction(conn_for_client):
        first, second = add_pattern(conn_for_client), add_pattern(conn_for_client)
        set_pattern_tags(conn_for_client, first, ["baby", "Bagel", "gift"])
        set_pattern_tags(conn_for_client, second, ["Bagel"])

    body = client.get("/api/tags", params={"q": "BA"}).json()

    assert [(tag["name"], tag["pattern_count"]) for tag in body["tags"]] == [
        ("Bagel", 2),
        ("baby", 1),
    ]


def test_tag_suggestions_without_a_query_are_the_twenty_most_used(client, conn_for_client):
    with transaction(conn_for_client):
        pattern_id = add_pattern(conn_for_client)
        set_pattern_tags(conn_for_client, pattern_id, [f"tag{i:02}" for i in range(25)])

    assert len(client.get("/api/tags").json()["tags"]) == 20


def test_a_tag_set_on_a_pattern_is_searchable(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        set_pattern_tags(conn, pattern_id, ["Weihnachten"])

    assert search_hits(conn, "Weihnachten") == [pattern_id]


def test_a_tag_over_the_length_limit_is_refused(conn):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        with pytest.raises(ValueError):
            set_pattern_tags(conn, pattern_id, ["x" * 51])


def test_decomposed_and_composed_names_are_the_same(client):
    client.post("/api/categories", json={"name": "A\u0308rmel"})

    again = client.post("/api/categories", json={"name": "\u00c4rmel"})

    assert again.status_code == 200


def test_tag_query_over_the_length_limit_is_rejected(client):
    assert client.get("/api/tags", params={"q": "x" * 51}).status_code == 422


def add_tagged_pattern(conn, *names):
    with transaction(conn):
        pattern_id = add_pattern(conn)
        set_pattern_tags(conn, pattern_id, names)
    return pattern_id


def tag_id_of(client, name):
    tags = client.get("/api/tags/all").json()["tags"]
    return next(tag["id"] for tag in tags if tag["name"] == name)


def listed_tags(client):
    tags = client.get("/api/tags/all").json()["tags"]
    return [(tag["name"], tag["pattern_count"]) for tag in tags]


def test_every_tag_is_listed_by_name_with_its_pattern_count(client, conn_for_client):
    add_tagged_pattern(conn_for_client, *(f"tag{i:02}" for i in range(25)))
    add_tagged_pattern(conn_for_client, "Zebra", "Ärmel", "baby", "tag00")

    tags = listed_tags(client)

    assert len(tags) == 28
    assert tags[:3] == [("Ärmel", 1), ("baby", 1), ("tag00", 2)]
    assert tags[-1] == ("Zebra", 1)


def test_renaming_a_tag_changes_it_on_every_pattern(client, conn_for_client):
    first = add_tagged_pattern(conn_for_client, "xmas", "gift")
    second = add_tagged_pattern(conn_for_client, "xmas")
    xmas = tag_id_of(client, "xmas")

    response = client.patch(f"/api/tags/{xmas}", json={"name": "  winter   holidays "})

    assert response.status_code == 200
    assert response.json() == {"id": xmas, "name": "winter holidays", "pattern_count": 2}
    assert listed_tags(client) == [("gift", 1), ("winter holidays", 2)]
    assert search_hits(conn_for_client, "holidays") == [first, second]
    assert search_hits(conn_for_client, "xmas") == []


def test_renaming_only_the_case_of_a_tag_is_allowed(client, conn_for_client):
    add_tagged_pattern(conn_for_client, "herbst")

    response = client.patch(f"/api/tags/{tag_id_of(client, 'herbst')}", json={"name": "Herbst"})

    assert response.status_code == 200
    assert listed_tags(client) == [("Herbst", 1)]


def test_renaming_a_tag_to_another_one_is_a_conflict_and_changes_nothing(client, conn_for_client):
    add_tagged_pattern(conn_for_client, "xmas")
    add_tagged_pattern(conn_for_client, "Christmas")

    response = client.patch(f"/api/tags/{tag_id_of(client, 'xmas')}", json={"name": "christmas"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "tag_exists"
    assert listed_tags(client) == [("Christmas", 1), ("xmas", 1)]


def test_merging_keeps_the_other_tag_once_on_each_pattern(client, conn_for_client):
    both = add_tagged_pattern(conn_for_client, "xmas", "christmas")
    only_old = add_tagged_pattern(conn_for_client, "xmas", "gift")
    only_new = add_tagged_pattern(conn_for_client, "christmas")
    christmas = tag_id_of(client, "christmas")

    response = client.post(
        f"/api/tags/{tag_id_of(client, 'xmas')}/merge", json={"into_tag_id": christmas}
    )

    assert response.status_code == 200
    assert response.json() == {"id": christmas, "name": "christmas", "pattern_count": 3}
    assert listed_tags(client) == [("christmas", 3), ("gift", 1)]
    assert search_hits(conn_for_client, "christmas") == [both, only_old, only_new]
    assert search_hits(conn_for_client, "xmas") == []


def test_merging_a_tag_into_itself_keeps_it(client, conn_for_client):
    add_tagged_pattern(conn_for_client, "xmas")
    xmas = tag_id_of(client, "xmas")

    response = client.post(f"/api/tags/{xmas}/merge", json={"into_tag_id": xmas})

    assert response.status_code == 200
    assert listed_tags(client) == [("xmas", 1)]


def test_deleting_a_tag_keeps_its_patterns(client, conn_for_client):
    pattern_id = add_tagged_pattern(conn_for_client, "xmas", "gift")

    response = client.delete(f"/api/tags/{tag_id_of(client, 'xmas')}")

    assert response.status_code == 204
    assert listed_tags(client) == [("gift", 1)]
    assert search_hits(conn_for_client, "xmas") == []
    assert search_hits(conn_for_client, "gift") == [pattern_id]


def test_an_unknown_tag_is_not_found(client, conn_for_client):
    add_tagged_pattern(conn_for_client, "xmas")
    xmas = tag_id_of(client, "xmas")

    responses = [
        client.patch("/api/tags/999", json={"name": "gift"}),
        client.delete("/api/tags/999"),
        client.post("/api/tags/999/merge", json={"into_tag_id": xmas}),
        client.post(f"/api/tags/{xmas}/merge", json={"into_tag_id": 999}),
    ]

    assert [response.status_code for response in responses] == [404] * 4
    assert {response.json()["error"]["code"] for response in responses} == {"tag_not_found"}
    assert listed_tags(client) == [("xmas", 1)]


@pytest.mark.parametrize("name", ["x" * 51, "", "   "])
def test_invalid_tag_names_are_rejected(client, conn_for_client, name):
    add_tagged_pattern(conn_for_client, "xmas")

    response = client.patch(f"/api/tags/{tag_id_of(client, 'xmas')}", json={"name": name})

    assert response.status_code == 422
    assert listed_tags(client) == [("xmas", 1)]
