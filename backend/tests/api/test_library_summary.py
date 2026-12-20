from hoopshelf.db.connection import transaction


def test_empty_library_has_three_zeros(client):
    assert client.get("/api/library/summary").json() == {
        "pattern_count": 0,
        "design_count": 0,
        "to_review_count": 0,
    }


def insert_pattern(conn, folder_name, status):
    cursor = conn.execute(
        "INSERT INTO patterns (title, status, folder_name, zip_name, zip_size_bytes, zip_sha256,"
        " title_suggestion, title_suggestion_source, title_suggestion_detail, created_at, updated_at)"
        " VALUES (?, ?, ?, 'a.zip', 1, ?, 't', 'zip_name', 'a.zip', 'now', 'now')",
        (folder_name, status, folder_name, folder_name),
    )
    return cursor.lastrowid


def test_summary_counts_patterns_designs_and_patterns_to_review(client, conn_for_client):
    with transaction(conn_for_client):
        reviewed = insert_pattern(conn_for_client, "one", "to_review")
        insert_pattern(conn_for_client, "two", "saved")
        for name in ("a", "b", "c"):
            conn_for_client.execute(
                "INSERT INTO designs (pattern_id, name) VALUES (?, ?)", (reviewed, name)
            )
    assert client.get("/api/library/summary").json() == {
        "pattern_count": 2,
        "design_count": 3,
        "to_review_count": 1,
    }
