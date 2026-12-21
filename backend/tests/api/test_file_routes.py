import pytest

from hoopshelf.db.connection import transaction


@pytest.fixture
def pattern(client, uploaded):
    return client.get(f"/api/patterns/{uploaded('autumn_leaves')}").json()


def stored_bytes(paths, conn, file_id):
    row = conn.execute(
        "SELECT files.stored_path, patterns.folder_name FROM files"
        " JOIN patterns ON patterns.id = files.pattern_id WHERE files.id = ?",
        (file_id,),
    ).fetchone()
    return (paths.pattern_files_dir(row["folder_name"]) / row["stored_path"]).read_bytes()


def test_download_is_an_attachment_under_the_file_name(client, pattern, paths, conn_for_client):
    file = pattern["designs"][0]["files"][1]

    response = client.get(file["download_url"])

    assert response.status_code == 200
    assert response.content == stored_bytes(paths, conn_for_client, file["id"])
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["content-disposition"] == f'attachment; filename="{file["name"]}"'
    assert response.headers["x-content-type-options"] == "nosniff"


def test_download_names_non_ascii_files_with_an_encoded_name(client, pattern, conn_for_client):
    file = pattern["instructions"][0]
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE files SET original_path = 'Anleitung/Stickanleitung Größe.pdf' WHERE id = ?",
            (file["id"],),
        )

    response = client.get(file["download_url"])

    assert (
        "filename*=utf-8''Stickanleitung%20Gr%C3%B6%C3%9Fe.pdf"
        in response.headers["content-disposition"]
    )


def test_pdf_instructions_are_viewed_inline(client, pattern):
    response = client.get(pattern["instructions"][0]["view_url"])

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.content.startswith(b"%PDF")


def test_other_files_are_not_viewable(client, pattern):
    response = client.get(f"/api/files/{pattern['designs'][0]['files'][1]['id']}/view")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_viewable", "params": {}}}
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("action", ["download", "view"])
def test_unknown_file_is_not_found(client, action):
    response = client.get(f"/api/files/999/{action}")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "file_not_found", "params": {}}}


def test_stored_path_outside_the_files_folder_is_refused(client, pattern, paths, conn_for_client):
    file = pattern["designs"][0]["files"][0]
    folder = conn_for_client.execute(
        "SELECT folder_name FROM patterns WHERE id = ?", (pattern["id"],)
    ).fetchone()["folder_name"]
    (paths.pattern_dir(folder) / "secret.txt").write_text("secret")
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE files SET stored_path = '../secret.txt' WHERE id = ?", (file["id"],)
        )

    response = client.get(file["download_url"])

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "file_not_found"


def test_file_of_an_unfinished_pattern_is_not_found(client, pattern, conn_for_client):
    file = pattern["designs"][0]["files"][0]
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE patterns SET folder_name = '.job-pending' WHERE id = ?", (pattern["id"],)
        )

    assert client.get(file["download_url"]).status_code == 404
