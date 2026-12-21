import hashlib
import io
import os
import zipfile

import pytest

from hoopshelf.api import downloads
from hoopshelf.db.connection import transaction


@pytest.fixture
def pattern_id(uploaded):
    return uploaded("autumn_leaves")


def pattern_row(conn, pattern_id):
    return conn.execute("SELECT * FROM patterns WHERE id = ?", (pattern_id,)).fetchone()


def archive_of(response):
    return zipfile.ZipFile(io.BytesIO(response.content))


def test_original_is_the_uploaded_zip_as_an_attachment(client, pattern_id, paths, conn_for_client):
    row = pattern_row(conn_for_client, pattern_id)

    response = client.get(f"/api/patterns/{pattern_id}/original")

    assert response.status_code == 200
    assert hashlib.sha256(response.content).hexdigest() == row["zip_sha256"]
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-disposition"] == f'attachment; filename="{row["zip_name"]}"'
    assert response.headers["x-content-type-options"] == "nosniff"


def test_original_with_a_non_ascii_name_has_an_encoded_file_name(
    client, pattern_id, paths, conn_for_client
):
    row = pattern_row(conn_for_client, pattern_id)
    original_dir = paths.pattern_original_dir(row["folder_name"])
    (original_dir / row["zip_name"]).rename(original_dir / "Herbstblätter_2026.zip")
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE patterns SET zip_name = 'Herbstblätter_2026.zip' WHERE id = ?", (pattern_id,)
        )

    response = client.get(f"/api/patterns/{pattern_id}/original")

    assert "filename*=utf-8''Herbstbl%C3%A4tter_2026.zip" in response.headers["content-disposition"]


def test_format_archive_holds_the_stored_files_of_that_format(
    client, pattern_id, paths, conn_for_client
):
    response = client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert "Herbstbl%C3%A4tter-Autumn-Leaves-Set_EXP.zip" in response.headers["content-disposition"]
    assert response.headers["x-content-type-options"] == "nosniff"
    archive = archive_of(response)
    names = archive.namelist()
    assert len(names) == 6
    assert all(name.endswith(".exp") and "/" not in name for name in names)
    folder = pattern_row(conn_for_client, pattern_id)["folder_name"]
    for name in names:
        stored = next(paths.pattern_files_dir(folder).rglob(name))
        assert archive.read(name) == stored.read_bytes()
    assert list(paths.outgoing_dir.iterdir()) == []


def test_entries_follow_the_natural_order_of_the_designs(client, pattern_id):
    names = archive_of(
        client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})
    ).namelist()

    designs = client.get(f"/api/patterns/{pattern_id}").json()["designs"]
    expected = [
        file["name"] for design in designs for file in design["files"] if file["format"] == "EXP"
    ]
    assert names == expected


def test_format_is_matched_without_regard_to_case(client, pattern_id):
    response = client.get(f"/api/patterns/{pattern_id}/download", params={"format": "exp"})

    assert response.status_code == 200
    assert len(archive_of(response).namelist()) == 6
    assert "_EXP.zip" in response.headers["content-disposition"]


@pytest.mark.parametrize("code", ["HUS", "ZZZ", "zip"])
def test_format_without_files_is_not_in_the_pattern(client, pattern_id, code):
    response = client.get(f"/api/patterns/{pattern_id}/download", params={"format": code})

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "format_not_in_pattern", "params": {}}}


def test_format_is_required(client, pattern_id):
    assert client.get(f"/api/patterns/{pattern_id}/download").status_code == 422


def test_file_moved_to_other_files_is_not_in_the_archive(client, pattern_id):
    detail = client.get(f"/api/patterns/{pattern_id}").json()
    moved = next(file for file in detail["designs"][0]["files"] if file["format"] == "EXP")
    response = client.patch(f"/api/files/{moved['id']}", json={"design_id": None})
    assert response.status_code == 200

    names = archive_of(
        client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})
    ).namelist()

    assert len(names) == 5
    assert moved["name"] not in names


def test_equal_names_from_different_folders_get_a_counter(
    client, pattern_id, paths, conn_for_client
):
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE files SET original_path = 'one/A.exp' WHERE original_path LIKE '%HB_eiche_130.exp'"
        )
        conn_for_client.execute(
            "UPDATE files SET original_path = 'two/a.EXP' WHERE original_path LIKE '%HB_eichel_130.exp'"
        )

    names = archive_of(
        client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})
    ).namelist()

    assert "A.exp" in names
    assert "a (2).EXP" in names


def test_missing_stored_file_fails_without_leaving_an_archive(
    client, pattern_id, paths, conn_for_client
):
    folder = pattern_row(conn_for_client, pattern_id)["folder_name"]
    next(paths.pattern_files_dir(folder).rglob("*.exp")).unlink()

    response = client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})

    assert response.status_code == 404
    assert list(paths.outgoing_dir.iterdir()) == []


def test_file_removed_while_the_archive_is_built_is_not_found(
    client, pattern_id, paths, monkeypatch
):
    write = downloads.write_format_archive

    def remove_first_then_write(entries, target):
        entries[0][1].unlink()
        return write(entries, target)

    monkeypatch.setattr(downloads, "write_format_archive", remove_first_then_write)

    response = client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "file_not_found", "params": {}}}
    assert list(paths.outgoing_dir.iterdir()) == []


def test_design_holding_the_format_twice_contributes_both_files(
    client, pattern_id, paths, conn_for_client
):
    designs = client.get(f"/api/patterns/{pattern_id}").json()["designs"]
    kept = next(file for file in designs[0]["files"] if file["format"] == "EXP")
    moved = next(file for file in designs[1]["files"] if file["format"] == "EXP")
    response = client.patch(f"/api/files/{moved['id']}", json={"design_id": designs[0]["id"]})
    assert response.status_code == 200
    with transaction(conn_for_client):
        for file_id, folder in ((kept["id"], "one"), (moved["id"], "two")):
            conn_for_client.execute(
                "UPDATE files SET original_path = ? WHERE id = ?", (f"{folder}/Leaf.exp", file_id)
            )
    stored = {
        row["id"]: paths.pattern_files_dir(pattern_row(conn_for_client, pattern_id)["folder_name"])
        / row["stored_path"]
        for row in conn_for_client.execute(
            "SELECT id, stored_path FROM files WHERE id IN (?, ?)", (kept["id"], moved["id"])
        )
    }

    archive = archive_of(
        client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})
    )

    assert len(archive.namelist()) == 6
    assert {archive.read("Leaf.exp"), archive.read("Leaf (2).exp")} == {
        stored[kept["id"]].read_bytes(),
        stored[moved["id"]].read_bytes(),
    }


@pytest.mark.parametrize("route", ["original", "download?format=EXP"])
def test_unknown_pattern_is_not_found(client, route):
    response = client.get(f"/api/patterns/999/{route}")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "pattern_not_found", "params": {}}}


@pytest.mark.parametrize("route", ["original", "download?format=EXP"])
def test_pattern_without_a_folder_is_not_found(client, pattern_id, conn_for_client, route):
    with transaction(conn_for_client):
        conn_for_client.execute("UPDATE patterns SET folder_name = '' WHERE id = ?", (pattern_id,))

    response = client.get(f"/api/patterns/{pattern_id}/{route}")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "file_not_found", "params": {}}}


def test_stored_path_leading_outside_the_files_folder_is_not_served(
    client, pattern_id, paths, conn_for_client, tmp_path
):
    secret = tmp_path / "secret.exp"
    secret.write_bytes(b"secret")
    files_dir = paths.pattern_files_dir(pattern_row(conn_for_client, pattern_id)["folder_name"])
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE files SET stored_path = ? WHERE pattern_id = ? AND format = 'EXP'",
            (os.path.relpath(secret, files_dir), pattern_id),
        )

    response = client.get(f"/api/patterns/{pattern_id}/download", params={"format": "EXP"})

    assert response.status_code == 404
    assert b"secret" not in response.content
    assert list(paths.outgoing_dir.iterdir()) == []


@pytest.mark.parametrize("zip_name", ["../original/../../secret.zip", "../../../../secret.zip"])
def test_zip_name_leading_outside_the_library_is_not_served(
    client, pattern_id, conn_for_client, tmp_path, zip_name
):
    (tmp_path / "secret.zip").write_bytes(b"secret")
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE patterns SET zip_name = ? WHERE id = ?", (zip_name, pattern_id)
        )

    response = client.get(f"/api/patterns/{pattern_id}/original")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "file_not_found", "params": {}}}


def test_original_linked_to_a_file_outside_the_library_is_not_served(
    client, pattern_id, paths, conn_for_client, tmp_path
):
    secret = tmp_path / "secret.zip"
    secret.write_bytes(b"secret")
    row = pattern_row(conn_for_client, pattern_id)
    original = paths.pattern_original_dir(row["folder_name"]) / row["zip_name"]
    original.unlink()
    original.symlink_to(secret)

    response = client.get(f"/api/patterns/{pattern_id}/original")

    assert response.status_code == 404
    assert b"secret" not in response.content
