import hashlib
import sqlite3
from uuid import uuid4

import pytest

from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import STEP_KEYS, create_job, get_job
from hoopshelf.ingest import pipeline
from hoopshelf.ingest.library import pattern_folder_name
from hoopshelf.main import prepare_storage
from tests.builders.scenarios import SCENARIOS


@pytest.fixture
def fox(uploaded):
    return uploaded("fox")


@pytest.fixture
def paths(client):
    return client.app.state.paths


def row_of(conn, pattern_id):
    return conn.execute("SELECT * FROM patterns WHERE id = ?", (pattern_id,)).fetchone()


def sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def original_zip(paths, conn, pattern_id):
    pattern = row_of(conn, pattern_id)
    return paths.pattern_original_dir(pattern["folder_name"]) / pattern["zip_name"]


def to_review_count(client):
    return client.get("/api/library/summary").json()["to_review_count"]


def search_hits(conn, query):
    return [
        row["rowid"]
        for row in conn.execute(
            "SELECT rowid FROM pattern_search WHERE pattern_search MATCH ?", (query,)
        )
    ]


def start_job_for(conn, pattern_id):
    with transaction(conn):
        return create_job(
            conn,
            job_id=uuid4().hex,
            kind="ingest",
            step_keys=[key for key in STEP_KEYS if key != "ai_suggestions"],
            done_step_keys=("uploading",),
            pattern_id=pattern_id,
        ).id


def assert_error(response, status_code, code):
    assert response.status_code == status_code, response.json()
    assert response.json()["error"]["code"] == code


def test_new_title_renames_the_folder_and_keeps_the_original_zip(
    client, conn_for_client, paths, fox
):
    old_folder = row_of(conn_for_client, fox)["folder_name"]
    digest = sha256_of(original_zip(paths, conn_for_client, fox))

    response = client.patch(f"/api/patterns/{fox}", json={"title": "  Fox in the forest  "})

    assert response.status_code == 200
    assert response.json()["title"] == "Fox in the forest"
    new_folder = row_of(conn_for_client, fox)["folder_name"]
    assert new_folder == f"Fox in the forest ({fox})"
    assert paths.pattern_dir(new_folder).is_dir()
    assert not paths.pattern_dir(old_folder).exists()
    assert sha256_of(original_zip(paths, conn_for_client, fox)) == digest
    assert search_hits(conn_for_client, '"forest"') == [fox]


def test_decomposed_title_and_notes_are_stored_composed(client, conn_for_client, fox):
    response = client.patch(
        f"/api/patterns/{fox}",
        json={"title": "Herbstbla\u0308tter", "notes": "Mit Vlies versta\u0308rken."},
    )

    assert response.status_code == 200
    row = row_of(conn_for_client, fox)
    assert row["title"] == "Herbstblätter"
    assert row["notes"] == "Mit Vlies verstärken."
    assert row["folder_name"] == f"Herbstblätter ({fox})"


def test_title_that_differs_only_in_case_renames_the_folder(client, conn_for_client, paths, fox):
    client.patch(f"/api/patterns/{fox}", json={"title": "fox"})

    response = client.patch(f"/api/patterns/{fox}", json={"title": "FOX"})

    assert response.status_code == 200
    folder_name = row_of(conn_for_client, fox)["folder_name"]
    assert folder_name == f"FOX ({fox})"
    assert [entry.name for entry in paths.library_dir.iterdir() if entry.name.endswith(")")] == [
        folder_name
    ]


def test_title_with_the_same_folder_name_keeps_the_folder(client, conn_for_client, paths, fox):
    client.patch(f"/api/patterns/{fox}", json={"title": "Fox"})

    response = client.patch(f"/api/patterns/{fox}", json={"title": "Fox?"})

    assert response.status_code == 200
    assert response.json()["title"] == "Fox?"
    assert row_of(conn_for_client, fox)["folder_name"] == f"Fox ({fox})"
    assert paths.pattern_dir(f"Fox ({fox})").is_dir()


def test_title_whose_folder_name_is_taken_changes_nothing(client, conn_for_client, paths, fox):
    before = row_of(conn_for_client, fox)
    paths.pattern_dir(pattern_folder_name("Taken", fox)).mkdir()

    response = client.patch(f"/api/patterns/{fox}", json={"title": "Taken", "notes": "x"})

    assert_error(response, 409, "folder_exists")
    assert dict(row_of(conn_for_client, fox)) == dict(before)
    assert paths.pattern_dir(before["folder_name"]).is_dir()


def test_a_failure_after_the_rename_moves_the_folder_back(
    client, conn_for_client, paths, fox, monkeypatch
):
    before = row_of(conn_for_client, fox)

    def fail(*args):
        raise RuntimeError("index unavailable")

    monkeypatch.setattr("hoopshelf.api.patterns.reindex_pattern", fail)

    with pytest.raises(RuntimeError):
        client.patch(f"/api/patterns/{fox}", json={"title": "Renamed"})

    assert dict(row_of(conn_for_client, fox)) == dict(before)
    assert paths.pattern_dir(before["folder_name"]).is_dir()
    assert not paths.pattern_dir(f"Renamed ({fox})").exists()


@pytest.mark.parametrize("title", ["", "   ", "x" * 201, None])
def test_invalid_title_is_rejected(client, conn_for_client, fox, title):
    before = row_of(conn_for_client, fox)

    response = client.patch(f"/api/patterns/{fox}", json={"title": title})

    assert_error(response, 422, "invalid_request")
    assert dict(row_of(conn_for_client, fox)) == dict(before)


def test_title_of_200_characters_is_accepted(client, fox):
    response = client.patch(f"/api/patterns/{fox}", json={"title": "x" * 200})

    assert response.status_code == 200
    assert response.json()["title"] == "x" * 200


def test_category_is_set_and_cleared(client, conn_for_client, fox):
    kids = client.post("/api/categories", json={"name": "Kids"}).json()["id"]

    assigned = client.patch(f"/api/patterns/{fox}", json={"category_id": kids})

    assert assigned.json()["category"] == {"id": kids, "name": "Kids"}
    assert search_hits(conn_for_client, '"Kids"') == [fox]
    cleared = client.patch(f"/api/patterns/{fox}", json={"category_id": None})
    assert cleared.json()["category"] is None
    assert search_hits(conn_for_client, '"Kids"') == []


def test_missing_category_is_rejected(client, conn_for_client, fox):
    before = row_of(conn_for_client, fox)

    response = client.patch(f"/api/patterns/{fox}", json={"category_id": 999, "notes": "x"})

    assert_error(response, 422, "invalid_request")
    assert dict(row_of(conn_for_client, fox)) == dict(before)


def test_tags_are_replaced_and_searchable(client, conn_for_client, fox):
    client.patch(f"/api/patterns/{fox}", json={"tags": ["Animals", "Forest"]})

    response = client.patch(f"/api/patterns/{fox}", json={"tags": ["  forest ", "Autumn", ""]})

    assert sorted(response.json()["tags"]) == ["Autumn", "Forest"]
    assert search_hits(conn_for_client, '"Autumn"') == [fox]
    assert search_hits(conn_for_client, '"Animals"') == []
    assert sorted(row["name"] for row in conn_for_client.execute("SELECT name FROM tags")) == [
        "Autumn",
        "Forest",
    ]


def test_tags_the_store_rejects_change_nothing(client, conn_for_client, fox, monkeypatch):
    before = row_of(conn_for_client, fox)

    def reject(conn, pattern_id, names):
        conn.execute("DELETE FROM pattern_tags WHERE pattern_id = ?", (pattern_id,))
        raise ValueError("Tag name too long")

    monkeypatch.setattr("hoopshelf.api.patterns.set_pattern_tags", reject)

    response = client.patch(f"/api/patterns/{fox}", json={"tags": ["Autumn"], "notes": "x"})

    assert_error(response, 422, "invalid_request")
    assert dict(row_of(conn_for_client, fox)) == dict(before)


def test_overlong_tag_is_rejected(client, conn_for_client, fox):
    client.patch(f"/api/patterns/{fox}", json={"tags": ["Forest"]})

    response = client.patch(f"/api/patterns/{fox}", json={"tags": ["Autumn", "x" * 51]})

    assert_error(response, 422, "invalid_request")
    assert client.get(f"/api/patterns/{fox}").json()["tags"] == ["Forest"]


def test_notes_become_searchable(client, conn_for_client, fox):
    response = client.patch(f"/api/patterns/{fox}", json={"notes": "Mit Vlies verstärken."})

    assert response.json()["notes"] == "Mit Vlies verstärken."
    assert search_hits(conn_for_client, '"vlies"*') == [fox]


def test_overlong_notes_are_rejected(client, fox):
    assert client.patch(f"/api/patterns/{fox}", json={"notes": "x" * 20_000}).status_code == 200

    response = client.patch(f"/api/patterns/{fox}", json={"notes": "x" * 20_001})

    assert_error(response, 422, "invalid_request")


def test_cover_is_chosen_from_the_images_of_the_pattern(client, uploaded):
    gnome = uploaded("christmas_gnome")
    images = client.get(f"/api/patterns/{gnome}").json()["images"]
    other = next(image for image in images if not image["is_cover"])

    response = client.patch(f"/api/patterns/{gnome}", json={"cover_image_id": other["id"]})

    assert response.status_code == 200
    body = response.json()
    assert [image["id"] for image in body["images"] if image["is_cover"]] == [other["id"]]
    assert body["cover"]["id"] == other["id"]


def test_cover_of_another_pattern_is_rejected(client, uploaded, fox):
    gnome = uploaded("christmas_gnome")
    image_of_gnome = client.get(f"/api/patterns/{gnome}").json()["images"][0]["id"]
    cover_before = client.get(f"/api/patterns/{fox}").json()["cover"]

    response = client.patch(f"/api/patterns/{fox}", json={"cover_image_id": image_of_gnome})

    assert_error(response, 422, "invalid_cover")
    assert client.get(f"/api/patterns/{fox}").json()["cover"] == cover_before


def test_saving_lowers_the_to_review_count(client, fox):
    before = to_review_count(client)

    response = client.patch(f"/api/patterns/{fox}", json={"status": "saved"})

    assert response.json()["status"] == "saved"
    assert to_review_count(client) == before - 1


def test_status_can_only_be_set_to_saved(client, fox):
    client.patch(f"/api/patterns/{fox}", json={"status": "saved"})

    response = client.patch(f"/api/patterns/{fox}", json={"status": "to_review"})

    assert_error(response, 422, "invalid_request")
    assert client.get(f"/api/patterns/{fox}").json()["status"] == "saved"


def test_unknown_fields_are_rejected(client, fox):
    response = client.patch(f"/api/patterns/{fox}", json={"folder_name": "elsewhere"})

    assert_error(response, 422, "invalid_request")


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"title": "Fox deluxe"},
        {"notes": "Soft fleece"},
        {"tags": ["Animals"]},
        {"status": "saved"},
    ],
)
def test_every_answer_is_the_complete_pattern(client, fox, body):
    response = client.patch(f"/api/patterns/{fox}", json=body)

    assert response.status_code == 200
    assert response.json() == client.get(f"/api/patterns/{fox}").json()


@pytest.mark.parametrize("body", [{"notes": "Soft fleece"}, {"tags": ["Animals"]}])
def test_updated_at_moves_with_an_edit(client, conn_for_client, fox, body):
    before = row_of(conn_for_client, fox)["updated_at"]

    client.patch(f"/api/patterns/{fox}", json=body)

    assert row_of(conn_for_client, fox)["updated_at"] > before


@pytest.mark.parametrize("body", [{"title": "Renamed"}, {"status": "saved"}])
def test_title_and_status_wait_for_an_active_job(client, conn_for_client, paths, fox, body):
    start_job_for(conn_for_client, fox)
    before = row_of(conn_for_client, fox)

    response = client.patch(f"/api/patterns/{fox}", json={**body, "notes": "Soft fleece"})

    assert_error(response, 409, "pattern_busy")
    assert dict(row_of(conn_for_client, fox)) == dict(before)
    assert paths.pattern_dir(before["folder_name"]).is_dir()


def test_other_fields_stay_editable_during_an_active_job(client, conn_for_client, fox):
    start_job_for(conn_for_client, fox)
    title = row_of(conn_for_client, fox)["title"]

    response = client.patch(
        f"/api/patterns/{fox}", json={"title": title, "notes": "Soft fleece", "tags": ["Animals"]}
    )

    assert response.status_code == 200
    assert response.json()["notes"] == "Soft fleece"
    assert response.json()["tags"] == ["Animals"]


def test_title_of_an_unfinished_pattern_cannot_change(client, conn_for_client, fox):
    with transaction(conn_for_client):
        conn_for_client.execute("UPDATE patterns SET folder_name = '.job-abc' WHERE id = ?", (fox,))

    response = client.patch(f"/api/patterns/{fox}", json={"title": "Renamed"})

    assert_error(response, 409, "pattern_busy")


def test_title_of_a_pattern_whose_folder_is_missing_cannot_change(
    client, conn_for_client, paths, fox
):
    folder_name = row_of(conn_for_client, fox)["folder_name"]
    paths.pattern_dir(folder_name).rename(paths.library_dir / "elsewhere")

    response = client.patch(f"/api/patterns/{fox}", json={"title": "Renamed"})

    assert_error(response, 409, "pattern_folder_missing")
    assert row_of(conn_for_client, fox)["folder_name"] == folder_name


def test_an_active_job_outweighs_a_missing_folder(client, conn_for_client, paths, fox):
    folder_name = row_of(conn_for_client, fox)["folder_name"]
    paths.pattern_dir(folder_name).rename(paths.library_dir / "elsewhere")
    start_job_for(conn_for_client, fox)

    response = client.patch(f"/api/patterns/{fox}", json={"title": "Renamed"})

    assert_error(response, 409, "pattern_busy")


@pytest.mark.parametrize("method", ["patch", "delete"])
def test_unknown_pattern_is_not_found(client, method):
    kwargs = {"json": {"notes": "x"}} if method == "patch" else {}

    response = getattr(client, method)("/api/patterns/999", **kwargs)

    assert_error(response, 404, "pattern_not_found")


def test_deleting_removes_everything_of_the_pattern(client, conn_for_client, paths, uploaded, fox):
    gnome = uploaded("christmas_gnome")
    client.patch(f"/api/patterns/{fox}", json={"tags": ["Animals", "Shared"]})
    client.patch(f"/api/patterns/{gnome}", json={"tags": ["Shared"]})
    folder_name = row_of(conn_for_client, fox)["folder_name"]
    assert paths.pattern_previews_dir(fox).is_dir()

    response = client.delete(f"/api/patterns/{fox}")

    assert response.status_code == 204
    assert row_of(conn_for_client, fox) is None
    assert not paths.pattern_dir(folder_name).exists()
    assert not paths.pattern_previews_dir(fox).exists()
    assert (
        conn_for_client.execute("SELECT 1 FROM pattern_search WHERE rowid = ?", (fox,)).fetchone()
        is None
    )
    assert [row["name"] for row in conn_for_client.execute("SELECT name FROM tags")] == ["Shared"]
    assert client.get(f"/api/patterns/{gnome}").json()["tags"] == ["Shared"]
    assert client.get(f"/api/patterns/{fox}").status_code == 404


def test_the_same_zip_can_be_uploaded_again_after_deleting(client, uploaded, fox):
    client.delete(f"/api/patterns/{fox}")

    again = uploaded("fox")

    assert again != fox
    assert client.get(f"/api/patterns/{again}").status_code == 200


def test_deleting_discards_the_active_job_of_the_pattern(client, conn_for_client, fox):
    job_id = start_job_for(conn_for_client, fox)

    response = client.delete(f"/api/patterns/{fox}")

    assert response.status_code == 204
    job = get_job(conn_for_client, job_id)
    assert job.state == "failed"
    assert job.error == {"code": "discarded", "params": {}}


def test_deleting_leaves_finished_jobs_alone(client, conn_for_client, fox):
    finished = conn_for_client.execute(
        "SELECT id, state, error FROM jobs WHERE pattern_id = ?", (fox,)
    ).fetchone()

    client.delete(f"/api/patterns/{fox}")

    job = get_job(conn_for_client, finished["id"])
    assert (job.state, job.error) == ("done", None)


def test_deleting_while_previews_are_drawn_stops_the_job_and_startup_clears_what_it_wrote(
    client, conn_for_client, paths, tmp_path, monkeypatch
):
    write = pipeline.write_derivatives
    deleted = []

    def delete_while_writing(source, thumb, full):
        if not deleted:
            pattern_id = int(thumb.parent.name)
            deleted.append(pattern_id)
            assert client.delete(f"/api/patterns/{pattern_id}").status_code == 204
        return write(source, thumb, full)

    monkeypatch.setattr(pipeline, "write_derivatives", delete_while_writing)
    zip_path = SCENARIOS["autumn_leaves"](tmp_path / "autumn_leaves.zip")
    job_id = client.post(
        "/api/uploads", params={"filename": zip_path.name}, content=zip_path.read_bytes()
    ).json()["job"]["id"]

    client.app.state.worker.run_pending()

    [pattern_id] = deleted
    job = get_job(conn_for_client, job_id)
    assert (job.state, job.error["code"]) == ("failed", "discarded")
    assert row_of(conn_for_client, pattern_id) is None
    assert paths.pattern_previews_dir(pattern_id).is_dir()
    prepare_storage(paths)
    assert not paths.pattern_previews_dir(pattern_id).exists()


def tombstones(conn):
    return [row[0] for row in conn.execute("SELECT folder_name FROM deleted_folders")]


def test_deleting_leaves_no_tombstone_once_the_folder_is_gone(client, conn_for_client, fox):
    client.delete(f"/api/patterns/{fox}")

    assert tombstones(conn_for_client) == []


def test_startup_clears_the_folder_a_failed_removal_left_behind(
    client, conn_for_client, paths, fox, monkeypatch
):
    folder_name = row_of(conn_for_client, fox)["folder_name"]

    def fail(*args):
        raise PermissionError("read-only")

    monkeypatch.setattr("hoopshelf.api.patterns.delete_pattern_folder", fail)

    assert client.delete(f"/api/patterns/{fox}").status_code == 204
    assert tombstones(conn_for_client) == [folder_name]
    assert paths.pattern_dir(folder_name).is_dir()
    prepare_storage(paths)
    assert not paths.pattern_dir(folder_name).exists()
    assert tombstones(conn_for_client) == []


def test_deleting_answers_no_content_when_the_tombstone_cannot_be_cleared(
    client, conn_for_client, paths, fox, monkeypatch, caplog
):
    folder_name = row_of(conn_for_client, fox)["folder_name"]

    def locked(*args):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr("hoopshelf.api.patterns.remove_folder_tombstone", locked)

    assert client.delete(f"/api/patterns/{fox}").status_code == 204
    assert client.get(f"/api/patterns/{fox}").status_code == 404
    assert tombstones(conn_for_client) == [folder_name]
    assert "tombstone" in caplog.text
    monkeypatch.undo()
    prepare_storage(paths)
    assert tombstones(conn_for_client) == []


def test_startup_goes_on_while_the_folder_of_a_deleted_pattern_cannot_be_removed(
    client, conn_for_client, paths, fox
):
    folder_name = row_of(conn_for_client, fox)["folder_name"]
    files_dir = paths.pattern_files_dir(folder_name)
    files_dir.chmod(0o555)
    try:
        assert client.delete(f"/api/patterns/{fox}").status_code == 204
        prepare_storage(paths)
        prepare_storage(paths)
        assert tombstones(conn_for_client) == [folder_name]
    finally:
        files_dir.chmod(0o755)

    prepare_storage(paths)
    assert not paths.pattern_dir(folder_name).exists()
    assert tombstones(conn_for_client) == []


def test_deleting_during_a_job_keeps_the_tombstone_for_files_the_job_still_moves(
    client, conn_for_client, paths, fox
):
    start_job_for(conn_for_client, fox)
    folder_name = row_of(conn_for_client, fox)["folder_name"]

    client.delete(f"/api/patterns/{fox}")
    paths.pattern_original_dir(folder_name).mkdir(parents=True)

    assert tombstones(conn_for_client) == [folder_name]
    prepare_storage(paths)
    assert not paths.pattern_dir(folder_name).exists()
    assert tombstones(conn_for_client) == []


def test_cover_chosen_while_previews_are_drawn_stays_after_the_job(
    client, conn_for_client, tmp_path, monkeypatch
):
    write = pipeline.write_derivatives
    calls = []
    chosen = []

    def choose_cover_while_writing(source, thumb, full):
        calls.append(thumb)
        if len(calls) == 3:
            pattern_id = int(thumb.parent.name)
            images = client.get(f"/api/patterns/{pattern_id}").json()["images"]
            chosen.append((pattern_id, images[1]["id"]))
            response = client.patch(
                f"/api/patterns/{pattern_id}", json={"cover_image_id": images[1]["id"]}
            )
            assert response.status_code == 200
        return write(source, thumb, full)

    monkeypatch.setattr(pipeline, "write_derivatives", choose_cover_while_writing)
    zip_path = SCENARIOS["autumn_leaves"](tmp_path / "autumn_leaves.zip")
    job_id = client.post(
        "/api/uploads", params={"filename": zip_path.name}, content=zip_path.read_bytes()
    ).json()["job"]["id"]

    client.app.state.worker.run_pending()

    [(pattern_id, image_id)] = chosen
    assert get_job(conn_for_client, job_id).state == "done"
    assert row_of(conn_for_client, pattern_id)["cover_image_id"] == image_id
