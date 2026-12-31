import io
import os
import zipfile

import pytest

from hoopshelf.api.security import MAX_REQUEST_BODY_BYTES
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import create_job
from hoopshelf.ingest import pattern_files
from hoopshelf.previews.images import SOURCE_FORMATS
from tests.api.test_split_and_merge import (
    SET_ONLY,
    ask_again,
    detail,
    files_on_disk,
    merge,
    names,
    run_ai_requests,
    split_by_motif,
)
from tests.builders.documents import pdf_bytes
from tests.builders.images import jpeg_bytes, solid_image_bytes

OWN_PDF = pdf_bytes([("Vliestabelle", 24), ("Ausreissvlies fuer Leinen", 11)])


@pytest.fixture
def autumn(client, uploaded):
    return uploaded("autumn_leaves")


def add(client, pattern_id, filename, content, **params):
    return client.post(
        f"/api/patterns/{pattern_id}/files",
        params={"filename": filename, **params},
        content=content,
        headers={"Content-Type": "application/octet-stream"},
    )


def added(client, pattern_id, filename, content, **params):
    response = add(client, pattern_id, filename, content, **params)
    assert response.status_code == 201, response.json()
    return response.json()


def add_photo(client, pattern_id, name="Kissen.jpg", content=None):
    return added(client, pattern_id, name, content or jpeg_bytes(400, 300), only_photos=True)


def error_code(response):
    return response.status_code, response.json()["error"]["code"]


def photos(pattern):
    return [image for image in pattern["images"] if image["kind"] == "photo"]


def photo_names(images):
    return [image["file"]["name"] for image in images]


def by_name(items, name):
    return next(item for item in items if item["name"] == name)


def hide(client, image_id, hidden=True):
    return client.patch(f"/api/images/{image_id}", json={"is_hidden": hidden})


def rename(client, file_id, stem):
    return client.post(f"/api/files/{file_id}/rename", json={"stem": stem})


def cover_of(pattern):
    return next(image for image in pattern["images"] if image["is_cover"])


class TestAddPhotos:
    def test_an_added_photo_follows_those_of_the_zip(self, client, paths, autumn):
        content = jpeg_bytes(400, 300)

        pattern = add_photo(client, autumn, "Ahorn im Rahmen.jpg", content)

        assert photo_names(photos(pattern)) == ["Herbst_Vorschau.jpg", "Ahorn im Rahmen.jpg"]
        assert [image["file"]["is_added"] for image in photos(pattern)] == [False, True]
        own = photos(pattern)[1]
        assert client.get(own["thumb_url"]).headers["content-type"] == "image/webp"
        assert client.get(own["full_url"]).status_code == 200
        assert client.get(own["file"]["download_url"]).content == content
        [folder] = [entry.name for entry in paths.library_dir.iterdir() if entry.name[0] != "."]
        assert "files/Ahorn im Rahmen.jpg" in files_on_disk(paths, folder)
        assert not list(paths.incoming_dir.iterdir())

    def test_the_cover_stays_and_the_zip_count_too(self, client, autumn):
        before = detail(client, autumn)

        pattern = add_photo(client, autumn)

        assert cover_of(pattern)["id"] == cover_of(before)["id"]
        assert pattern["zip_file_count"] == before["zip_file_count"] == before["file_count"]
        assert pattern["file_count"] == before["file_count"] + 1

    @pytest.mark.parametrize("fmt", SOURCE_FORMATS)
    def test_takes_every_format_of_a_zip(self, client, autumn, fmt):
        name = f"Kissen.{fmt.lower()}"

        pattern = add_photo(client, autumn, name, solid_image_bytes(40, 30, fmt=fmt))

        assert photo_names(photos(pattern))[-1] == name

    def test_a_taken_name_gets_a_number(self, client, autumn):
        add_photo(client, autumn, "herbst_vorschau.JPG")

        pattern = add_photo(client, autumn, "Herbst_Vorschau.jpg")

        assert photo_names(photos(pattern)) == [
            "Herbst_Vorschau.jpg",
            "herbst_vorschau (2).JPG",
            "Herbst_Vorschau (3).jpg",
        ]

    def test_a_file_put_into_the_folder_by_hand_is_never_replaced(
        self, client, conn_for_client, paths, autumn
    ):
        folder = conn_for_client.execute("SELECT folder_name FROM patterns").fetchone()[0]
        by_hand = paths.pattern_files_dir(folder) / "Kissen.jpg"
        by_hand.write_text("mine")

        pattern = add_photo(client, autumn, "Kissen.jpg")

        assert by_hand.read_text() == "mine"
        assert photo_names(photos(pattern))[-1] == "Kissen (2).jpg"

    @pytest.mark.parametrize("name", ["IMG_2047.heic", "Anleitung.pdf", "Fuchs.zip", "ohne"])
    def test_other_formats_are_refused(self, client, autumn, name):
        response = add(client, autumn, name, b"content", only_photos=True)

        assert error_code(response) == (415, "photo_format_unsupported")

    def test_a_broken_photo_leaves_nothing_behind(self, client, paths, autumn):
        before = detail(client, autumn)
        previews = sorted(paths.pattern_previews_dir(autumn).iterdir())

        response = add(client, autumn, "Kissen.jpg", b"no picture", only_photos=True)

        assert error_code(response) == (422, "photo_unreadable")
        assert detail(client, autumn) == before
        assert sorted(paths.pattern_previews_dir(autumn).iterdir()) == previews
        assert not list(paths.incoming_dir.iterdir())

    def test_a_deleted_own_photo_is_gone_and_the_cover_moves_on(self, client, autumn):
        pattern = add_photo(client, autumn)
        own = photos(pattern)[-1]
        client.patch(f"/api/patterns/{autumn}", json={"cover_image_id": own["id"]})

        pattern = client.delete(f"/api/files/{own['file_id']}").json()

        assert photo_names(photos(pattern)) == ["Herbst_Vorschau.jpg"]
        assert cover_of(pattern)["file"]["name"] == "Herbst_Vorschau.jpg"
        assert client.get(own["thumb_url"]).status_code == 404


class TestAddFiles:
    def test_an_instruction_is_read_drawn_and_found(self, client, autumn):
        pattern = added(client, autumn, "Vliestabelle.pdf", OWN_PDF)

        instruction = by_name(pattern["instructions"], "Vliestabelle.pdf")
        assert instruction["is_added"]
        assert (instruction["heading"], instruction["page_count"]) == ("Vliestabelle", 1)
        assert client.get(instruction["page_preview"]["url"]).status_code == 200
        assert client.get(instruction["view_url"]).content == OWN_PDF
        found = client.get("/api/patterns", params={"q": "Ausreissvlies"}).json()
        assert [item["id"] for item in found["items"]] == [autumn]

    def test_any_other_file_joins_the_other_files(self, client, autumn):
        pattern = added(client, autumn, "Garnliste.xlsx", b"list")

        files = {file["name"]: file["is_added"] for file in pattern["other_files"]}
        assert files == {"Lizenz_Nutzungsbedingungen.txt": False, "Garnliste.xlsx": True}

    def test_a_picture_becomes_a_photo(self, client, autumn):
        pattern = added(client, autumn, "Kissen.jpg", jpeg_bytes(40, 30))

        assert photo_names(photos(pattern))[-1] == "Kissen.jpg"

    @pytest.mark.parametrize("name", ["Fuchs.pes", "Fuchs.EXP", "Fuchs.zip", "Fuchs.emb"])
    def test_embroidery_files_and_zips_belong_into_an_upload(self, client, autumn, name):
        assert error_code(add(client, autumn, name, b"x")) == (415, "file_needs_upload")

    def test_an_empty_file_is_refused(self, client, autumn):
        assert error_code(add(client, autumn, "leer.txt", b"")) == (400, "empty_upload")

    def test_an_unknown_pattern_is_not_found(self, client, paths, autumn):
        assert error_code(add(client, 999, "a.txt", b"x")) == (404, "pattern_not_found")
        assert not list(paths.incoming_dir.iterdir())
        assert not paths.pattern_previews_dir(999).exists()

    def test_a_busy_pattern_takes_no_file(self, client, conn_for_client, autumn):
        with transaction(conn_for_client):
            create_job(
                conn_for_client,
                job_id="busy",
                kind="ingest",
                step_keys=("unpacking",),
                pattern_id=autumn,
            )

        assert error_code(add(client, autumn, "a.txt", b"x")) == (409, "pattern_busy")

    def test_passes_the_limit_of_other_requests_but_not_that_of_uploads(
        self, client, config, autumn
    ):
        large = b"x" * (MAX_REQUEST_BODY_BYTES * 2)
        added(client, autumn, "gross.txt", large)

        too_large = b"x" * (config.max_upload_bytes + 1)

        assert error_code(add(client, autumn, "zu_gross.txt", too_large)) == (
            413,
            "upload_too_large",
        )

    @pytest.mark.parametrize(
        ("name", "stored"),
        [
            ("../../etc/passwd", "_.._etc_passwd"),
            ("..\\boot.ini", "_boot.ini"),
            (".hidden.txt", "hidden.txt"),
            ("a:b?.txt", "a_b_.txt"),
            ("CON.txt", "_CON.txt"),
            ("...", "file"),
        ],
    )
    def test_the_name_is_safe_on_every_file_system(self, client, autumn, name, stored):
        pattern = added(client, autumn, name, b"x")

        assert by_name(pattern["other_files"], stored)["is_added"]

    def test_a_failure_while_storing_leaves_no_file(
        self, client, conn_for_client, paths, autumn, monkeypatch
    ):
        folder = conn_for_client.execute("SELECT folder_name FROM patterns").fetchone()[0]
        before = files_on_disk(paths, folder)

        def fail(*_args):
            raise RuntimeError("disk full")

        monkeypatch.setattr(pattern_files, "finish_correction", fail)
        with pytest.raises(RuntimeError):
            add(client, autumn, "a.txt", b"x")

        assert files_on_disk(paths, folder) == before


class TestRename:
    def test_shown_downloaded_and_stored_under_the_new_name(
        self, client, conn_for_client, paths, autumn
    ):
        file = by_name(detail(client, autumn)["instructions"], "Herbst_Anleitung.pdf")

        pattern = rename(client, file["id"], "  Sticken nein ").json()

        renamed = by_name(pattern["instructions"], "Sticken nein.pdf")
        assert renamed["page_preview"] == file["page_preview"]
        response = client.get(renamed["download_url"])
        assert "Sticken%20nein.pdf" in response.headers["content-disposition"]
        assert client.get(renamed["view_url"]).status_code == 200
        folder = conn_for_client.execute("SELECT folder_name FROM patterns").fetchone()[0]
        stored = files_on_disk(paths, folder)
        assert "files/Sticken nein.pdf" in stored
        assert "files/Herbst_Anleitung.pdf" not in stored

    def test_the_original_zip_keeps_the_old_name(self, client, autumn):
        pattern = detail(client, autumn)
        rename(client, pattern["instructions"][0]["id"], "Neu")

        original = client.get(pattern["zips"][0]["download_url"]).content

        assert "Herbst_Anleitung.pdf" in zipfile.ZipFile(io.BytesIO(original)).namelist()

    def test_a_typed_extension_is_not_doubled(self, client, autumn):
        file = detail(client, autumn)["instructions"][0]

        assert names(rename(client, file["id"], "Neu.PDF").json()["instructions"]) == ["Neu.pdf"]

    def test_only_the_case_can_change(self, client, autumn):
        file = detail(client, autumn)["instructions"][0]

        pattern = rename(client, file["id"], "HERBST_anleitung").json()

        assert names(pattern["instructions"]) == ["HERBST_anleitung.pdf"]
        assert client.get(pattern["instructions"][0]["download_url"]).status_code == 200

    @pytest.mark.parametrize(
        ("stem", "expected"),
        [
            ("  ", (422, "file_name_missing")),
            (".pdf", (422, "file_name_missing")),
            ("..", (422, "file_name_missing")),
            ("a/b", (422, "file_name_invalid")),
            ("Vlies: Tabelle", (422, "file_name_invalid")),
            ("a\nb", (422, "file_name_invalid")),
            ("vliestabelle", (409, "file_name_taken")),
        ],
    )
    def test_names_that_cannot_be_used(self, client, autumn, stem, expected):
        added(client, autumn, "Vliestabelle.pdf", OWN_PDF)
        file = by_name(detail(client, autumn)["instructions"], "Herbst_Anleitung.pdf")

        assert error_code(rename(client, file["id"], stem)) == expected

    def test_a_file_put_into_the_folder_by_hand_keeps_its_name(
        self, client, conn_for_client, paths, autumn
    ):
        folder = conn_for_client.execute("SELECT folder_name FROM patterns").fetchone()[0]
        (paths.pattern_files_dir(folder) / "Neu.pdf").write_text("mine")
        file = detail(client, autumn)["instructions"][0]

        assert error_code(rename(client, file["id"], "Neu")) == (409, "file_name_taken")

    def test_files_of_a_design_go_by_the_name_of_the_design(self, client, autumn):
        pattern = detail(client, autumn)
        [embroidery, *_] = pattern["designs"][0]["files"]

        assert not embroidery["can_rename"]
        assert error_code(rename(client, embroidery["id"], "x")) == (422, "file_not_renamable")
        assert all(file["can_rename"] for file in pattern["other_files"])
        assert all(file["can_rename"] for file in pattern["instructions"])

    def test_an_exp_keeps_its_name_while_a_companion_depends_on_it(self, client, uploaded):
        pattern = detail(client, uploaded("bernina"))
        exp = next(
            file
            for design in pattern["designs"]
            for file in design["files"]
            if file["companion_ids"]
        )

        loose = client.patch(f"/api/files/{exp['id']}", json={"design_id": None}).json()

        pair = {exp["id"], *exp["companion_ids"]}
        assert {file["id"] for file in loose["other_files"] if not file["can_rename"]} == pair

    def test_a_failure_brings_the_old_name_back(
        self, client, conn_for_client, paths, autumn, monkeypatch
    ):
        folder = conn_for_client.execute("SELECT folder_name FROM patterns").fetchone()[0]
        before = files_on_disk(paths, folder)
        file = detail(client, autumn)["instructions"][0]

        def fail(*_args):
            raise RuntimeError("database is gone")

        monkeypatch.setattr(pattern_files, "finish_correction", fail)
        with pytest.raises(RuntimeError):
            rename(client, file["id"], "Neu")

        assert files_on_disk(paths, folder) == before

    def test_a_file_missing_in_the_library_is_not_found(
        self, client, conn_for_client, paths, autumn
    ):
        folder = conn_for_client.execute("SELECT folder_name FROM patterns").fetchone()[0]
        os.unlink(paths.pattern_files_dir(folder) / "Herbst_Anleitung.pdf")
        file = detail(client, autumn)["instructions"][0]

        assert error_code(rename(client, file["id"], "Neu")) == (404, "file_not_found")


class TestHidePhotos:
    def test_a_hidden_photo_makes_room_and_comes_back(self, client, autumn):
        [photo] = photos(detail(client, autumn))

        hidden = hide(client, photo["id"]).json()

        assert photos(hidden) == []
        assert photo_names(hidden["hidden_photos"]) == ["Herbst_Vorschau.jpg"]
        assert cover_of(hidden)["kind"] == "stitch"
        shown = hide(client, photo["id"], hidden=False).json()
        assert photo_names(photos(shown)) == ["Herbst_Vorschau.jpg"]
        assert shown["hidden_photos"] == []
        assert cover_of(shown)["id"] == cover_of(hidden)["id"]

    def test_the_next_photo_becomes_the_cover(self, client, autumn):
        pattern = add_photo(client, autumn)

        hidden = hide(client, photos(pattern)[0]["id"]).json()

        assert cover_of(hidden)["file"]["name"] == "Kissen.jpg"

    def test_a_hidden_photo_cannot_be_the_cover(self, client, autumn):
        [photo] = photos(detail(client, autumn))
        hide(client, photo["id"])

        response = client.patch(f"/api/patterns/{autumn}", json={"cover_image_id": photo["id"]})

        assert error_code(response) == (422, "invalid_cover")

    def test_a_stitch_preview_stays(self, client, autumn):
        stitch = next(i for i in detail(client, autumn)["images"] if i["kind"] == "stitch")

        assert error_code(hide(client, stitch["id"])) == (422, "image_not_hideable")
        assert error_code(hide(client, 9999)) == (404, "image_not_found")

    def test_a_hidden_photo_stays_out_of_ai_requests(self, client, autumn, ai_service, enable_ai):
        enable_ai(ai_service.url)
        [photo] = photos(detail(client, autumn))
        hide(client, photo["id"])

        text, _ = ask_again(client, autumn, ai_service)

        assert "Herbst_Vorschau.jpg" not in text
        assert "Herbst_Anleitung.pdf" in text


class TestSplitAndMerge:
    @pytest.fixture
    def managed(self, client, autumn):
        """The autumn set with a hidden photo, a renamed file and own files."""
        pattern = detail(client, autumn)
        hide(client, photos(pattern)[0]["id"])
        rename(client, pattern["instructions"][0]["id"], "Sticken")
        add_photo(client, autumn)
        added(client, autumn, "Vliestabelle.pdf", OWN_PDF)
        return autumn

    def assert_managed(self, client, pattern):
        assert photo_names(photos(pattern)) == ["Kissen.jpg"]
        assert photos(pattern)[0]["file"]["is_added"]
        assert photo_names(pattern["hidden_photos"]) == ["Herbst_Vorschau.jpg"]
        assert sorted(names(pattern["instructions"])) == ["Sticken.pdf", "Vliestabelle.pdf"]
        for file in pattern["instructions"]:
            response = client.get(file["download_url"])
            assert file["name"] in response.headers["content-disposition"]

    def test_every_part_keeps_what_was_managed_and_a_merge_brings_it_back_once(
        self, client, managed
    ):
        parts = split_by_motif(client, managed)
        for part in parts:
            self.assert_managed(client, detail(client, part))

        merged = merge(client, parts).json()["id"]

        self.assert_managed(client, detail(client, merged))

    def test_own_files_of_a_split_set_stay_out_of_ai_requests(
        self, client, managed, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)
        text, _ = ask_again(client, managed, ai_service)
        assert "Vliestabelle.pdf" in text

        split_by_motif(client, managed)

        for text, _ in run_ai_requests(client, ai_service):
            assert not [name for name in (*SET_ONLY, "Kissen", "Vliestabelle") if name in text]
