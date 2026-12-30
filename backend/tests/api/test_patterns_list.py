import pytest

from hoopshelf.api.presenters import present_pattern_summaries
from hoopshelf.db.connection import transaction
from hoopshelf.settings.store import Settings, save_settings


@pytest.fixture(autouse=True)
def prefer_exp(client, conn_for_client):
    with transaction(conn_for_client):
        save_settings(conn_for_client, {"preferred_format": "EXP"})


def test_autumn_leaves_is_summarized_for_the_card(client, uploaded):
    pattern_id = uploaded("autumn_leaves")

    body = client.get("/api/patterns").json()

    assert body["total"] == 1
    [item] = body["items"]
    assert item["id"] == pattern_id
    assert item["design_count"] == 6
    assert item["formats"] == ["EXP", "PES", "JEF", "DST"]
    assert item["preferred_format"] == "EXP"
    assert item["has_preferred_format"] is True
    assert item["cover"]["kind"] == "photo"
    assert item["cover"]["thumb_url"].startswith(f"/api/images/{item['cover']['id']}/thumb?v=")
    assert item["status"] == "to_review"
    assert item["match"] is None


def test_pattern_without_the_preferred_format_says_so(client, uploaded):
    uploaded("christmas_gnome")

    [item] = client.get("/api/patterns").json()["items"]

    assert item["has_preferred_format"] is False
    assert item["formats"] == ["PES", "JEF", "HUS"]


def test_status_filter_splits_the_library(client, uploaded):
    uploaded("autumn_leaves")

    assert client.get("/api/patterns?status=saved").json() == {"items": [], "total": 0}
    assert client.get("/api/patterns?status=to_review").json()["total"] == 1


@pytest.mark.parametrize("query", ["status=done", "limit=0", "limit=201", "offset=-1"])
def test_invalid_query_is_rejected(client, query):
    assert client.get(f"/api/patterns?{query}").status_code == 422


def test_newest_pattern_comes_first_and_pages_are_cut_by_limit_and_offset(
    client, uploaded, conn_for_client
):
    first = uploaded("autumn_leaves")
    second = uploaded("christmas_gnome")
    with transaction(conn_for_client):
        conn_for_client.execute("UPDATE patterns SET created_at = '2026-01-01T00:00:00Z'")

    ids = [item["id"] for item in client.get("/api/patterns").json()["items"]]
    assert ids == [second, first]

    page = client.get("/api/patterns?limit=1&offset=1").json()
    assert [item["id"] for item in page["items"]] == [first]
    assert page["total"] == 2


def test_category_and_tags_are_presented_with_tags_sorted_ignoring_case(
    client, uploaded, conn_for_client
):
    pattern_id = uploaded("autumn_leaves")
    with transaction(conn_for_client):
        category_id = conn_for_client.execute(
            "INSERT INTO categories (name) VALUES ('Seasonal')"
        ).lastrowid
        conn_for_client.execute(
            "UPDATE patterns SET category_id = ? WHERE id = ?", (category_id, pattern_id)
        )
        for name in ("zebra", "Apple", "mango"):
            tag_id = conn_for_client.execute(
                "INSERT INTO tags (name) VALUES (?)", (name,)
            ).lastrowid
            conn_for_client.execute(
                "INSERT INTO pattern_tags (pattern_id, tag_id) VALUES (?, ?)",
                (pattern_id, tag_id),
            )

    [item] = client.get("/api/patterns").json()["items"]

    assert item["category"] == {"id": category_id, "name": "Seasonal"}
    assert item["tags"] == ["Apple", "mango", "zebra"]


def test_summary_counts_an_uploaded_pattern_as_to_review_only(client, uploaded):
    uploaded("autumn_leaves")

    assert client.get("/api/library/summary").json() == {
        "pattern_count": 0,
        "design_count": 0,
        "to_review_count": 1,
    }


def count_statements(conn, pattern_ids):
    statements = []
    conn.set_trace_callback(statements.append)
    present_pattern_summaries(conn, pattern_ids, Settings())
    conn.set_trace_callback(None)
    return len(statements)


def test_query_count_does_not_grow_with_the_number_of_patterns(client, uploaded, conn_for_client):
    first = uploaded("autumn_leaves")
    one_pattern = count_statements(conn_for_client, [first])

    more = [first, uploaded("christmas_gnome"), uploaded("fox")]

    assert count_statements(conn_for_client, more) == one_pattern
