from hoopshelf.db.connection import transaction


def test_empty_library_has_three_zeros(client):
    assert client.get("/api/library/summary").json() == {
        "pattern_count": 0,
        "design_count": 0,
        "to_review_count": 0,
    }


def insert_pattern(conn, folder_name, status):
    cursor = conn.execute(
        "INSERT INTO patterns (title, status, folder_name,"
        " title_suggestion, title_suggestion_source, title_suggestion_detail, created_at, updated_at)"
        " VALUES (?, ?, ?, 't', 'zip_name', 'a.zip', 'now', 'now')",
        (folder_name, status, folder_name),
    )
    return cursor.lastrowid


def test_summary_counts_saved_patterns_apart_from_those_to_review(client, conn_for_client):
    with transaction(conn_for_client):
        to_review = insert_pattern(conn_for_client, "one", "to_review")
        saved = insert_pattern(conn_for_client, "two", "saved")
        insert_pattern(conn_for_client, "three", "saved")
        for pattern_id, name in ((to_review, "a"), (saved, "b"), (saved, "c"), (saved, "d")):
            conn_for_client.execute(
                "INSERT INTO designs (pattern_id, name) VALUES (?, ?)", (pattern_id, name)
            )
    assert client.get("/api/library/summary").json() == {
        "pattern_count": 2,
        "design_count": 3,
        "to_review_count": 1,
    }
