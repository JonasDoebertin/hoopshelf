import threading

import pytest
from fastapi.testclient import TestClient

from hoopshelf.ai.job import collect_request
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import get_job
from hoopshelf.db.migrate import migrate
from hoopshelf.db.patterns import (
    choose_default_cover,
    get_pattern,
    insert_image,
    list_designs,
    list_files,
    list_images,
    set_cover,
)
from hoopshelf.ingest.corrections import move_file
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.pipeline import make_ingest_handler
from hoopshelf.ingest.sorting import FILE_SORTING_VERSION, sort_outdated_patterns
from hoopshelf.jobs.worker import Worker
from hoopshelf.main import create_app
from hoopshelf.settings.store import load_settings
from tests.builders.scenarios import bernina_zip, fruit_minis_zip
from tests.conftest import stage_upload

COMPANIONS = ("Fox.inf", "Fox.bmp", "Owl.inf", "Owl.bmp")


@pytest.fixture
def conn(paths):
    paths.ensure_directories()
    connection = connect(paths.db_file)
    migrate(connection)
    yield connection
    connection.close()


@pytest.fixture
def pattern_id(paths, conn, tmp_path):
    job = stage_upload(paths, conn, bernina_zip(tmp_path / "bernina.zip"))
    Worker(paths.db_file, {"ingest": make_ingest_handler(paths, IngestLimits())}).run_pending()
    finished = get_job(conn, job.id)
    assert finished.state == "done"
    return finished.pattern_id


@pytest.fixture
def old_pattern_id(paths, conn, pattern_id):
    """The pattern as a version without the companion rules took it in, a BMP as its cover."""
    with transaction(conn):
        for file in list_files(conn, pattern_id):
            if file["name"] in COMPANIONS or file["name"].endswith(".art80"):
                kind = "image" if file["name"].endswith(".bmp") else "other"
                conn.execute(
                    "UPDATE files SET design_id = NULL, format = NULL, kind = ? WHERE id = ?",
                    (kind, file["id"]),
                )
                if kind == "image":
                    image_id = insert_image(
                        conn,
                        pattern_id=pattern_id,
                        kind="photo",
                        file_id=file["id"],
                        design_id=None,
                        drawing_version=1,
                    )
                    for size in ("thumb", "full"):
                        paths.image_derivative(pattern_id, image_id, size).write_bytes(b"photo")
        set_cover(conn, pattern_id, choose_default_cover(conn, pattern_id))
        conn.execute("UPDATE patterns SET file_sorting_version = 0, updated_at = 'then'")
    return pattern_id


def sort(conn, paths, stop_event=None):
    sort_outdated_patterns(conn, paths, stop_event or threading.Event())


def places(conn, pattern_id):
    names = {design["id"]: design["name"] for design in list_designs(conn, pattern_id)}
    return {
        file["name"]: (names.get(file["design_id"]), file["kind"], file["format"])
        for file in list_files(conn, pattern_id)
        if file["format"] not in ("EXP", "PES")
    }


SORTED = {
    "Fox.inf": ("Fox", "other", "INF"),
    "Fox.bmp": ("Fox", "other", "BMP"),
    "Fox.art80": ("Fox", "embroidery", "ART80"),
    "Owl.inf": ("Owl", "other", "INF"),
    "Owl.bmp": ("Owl", "other", "BMP"),
    "Preview.bmp": (None, "image", None),
    "Shop.inf": (None, "other", None),
}


def photo_names(conn, pattern_id):
    names = {file["id"]: file["name"] for file in list_files(conn, pattern_id)}
    return [names[image["file_id"]] for image in list_images(conn, pattern_id) if image["file_id"]]


def test_an_upload_keeps_companions_with_their_design(paths, conn, pattern_id):
    assert places(conn, pattern_id) == SORTED
    assert photo_names(conn, pattern_id) == ["Preview.bmp"]
    assert get_pattern(conn, pattern_id)["file_sorting_version"] == FILE_SORTING_VERSION


def test_companions_do_not_count_as_formats(conn, pattern_id):
    row = conn.execute("SELECT result FROM jobs WHERE pattern_id = ?", (pattern_id,)).fetchone()
    assert '"format_count": 3' in row["result"]


def test_the_ai_service_gets_no_companion(paths, conn, pattern_id):
    request = collect_request(conn, paths, load_settings(conn), pattern_id)

    assert request.other_file_names == ("Preview.bmp", "Shop.inf")
    assert len(request.images_jpeg) == 3


def test_an_old_pattern_is_sorted_like_a_new_upload(paths, conn, old_pattern_id):
    before = {image["id"] for image in list_images(conn, old_pattern_id)}

    sort(conn, paths)

    assert places(conn, old_pattern_id) == SORTED
    assert photo_names(conn, old_pattern_id) == ["Preview.bmp"]
    pattern = get_pattern(conn, old_pattern_id)
    images = {image["id"]: image for image in list_images(conn, old_pattern_id)}
    assert images[pattern["cover_image_id"]]["kind"] == "photo"
    assert (pattern["updated_at"], pattern["file_sorting_version"]) == (
        "then",
        FILE_SORTING_VERSION,
    )
    removed = before - set(images)
    assert len(removed) == 2
    for image_id in removed:
        assert not paths.image_derivative(old_pattern_id, image_id, "thumb").exists()


def test_a_pattern_is_sorted_once_so_corrections_stay(paths, conn, old_pattern_id):
    sort(conn, paths)
    inf = next(file for file in list_files(conn, old_pattern_id) if file["name"] == "Fox.inf")
    move_file(conn, paths, load_settings(conn), inf["id"], None)

    sort(conn, paths)

    assert places(conn, old_pattern_id)["Fox.inf"] == (None, "other", None)


def test_a_file_someone_put_into_another_design_stays_there(paths, conn, old_pattern_id):
    owl = next(design for design in list_designs(conn, old_pattern_id) if design["name"] == "Owl")
    inf = next(file for file in list_files(conn, old_pattern_id) if file["name"] == "Fox.inf")
    move_file(conn, paths, load_settings(conn), inf["id"], owl["id"])

    sort(conn, paths)

    assert places(conn, old_pattern_id)["Fox.inf"] == ("Owl", "other", "INF")


def test_a_pattern_a_job_works_on_waits_for_the_next_start(paths, conn, old_pattern_id):
    with transaction(conn):
        conn.execute(
            "UPDATE jobs SET state = 'queued', steps = json_set(steps, '$[4].state', 'pending')"
        )

    sort(conn, paths)

    assert get_pattern(conn, old_pattern_id)["file_sorting_version"] == 0
    assert places(conn, old_pattern_id)["Fox.inf"] == (None, "other", None)


def test_a_stopped_run_leaves_the_rest_for_the_next_start(paths, conn, old_pattern_id):
    stop_event = threading.Event()
    stop_event.set()

    sort(conn, paths, stop_event)

    assert get_pattern(conn, old_pattern_id)["file_sorting_version"] == 0


def test_the_app_sorts_old_patterns_after_its_start(config, conn, old_pattern_id):
    app = create_app(config)
    with TestClient(app):
        app.state.library_upkeep.join(10)

    assert places(conn, old_pattern_id) == SORTED


@pytest.fixture
def fruit_id(paths, conn, tmp_path):
    """A set as version 1 of the rules sorted it, with every instruction left to the pattern."""
    job = stage_upload(paths, conn, fruit_minis_zip(tmp_path / "fruit.zip"))
    Worker(paths.db_file, {"ingest": make_ingest_handler(paths, IngestLimits())}).run_pending()
    pattern_id = get_job(conn, job.id).pattern_id
    with transaction(conn):
        conn.execute("UPDATE files SET design_id = NULL WHERE kind = 'instruction'")
        conn.execute("UPDATE patterns SET file_sorting_version = 1")
    return pattern_id


def test_instructions_of_an_old_pattern_join_their_designs(paths, conn, fruit_id):
    sort(conn, paths)

    assert places(conn, fruit_id) == {
        "_Overview.pdf": ("Apple", "instruction", None),
        "Pear.pdf": ("Pear", "instruction", None),
        "Manual.pdf": (None, "instruction", None),
    }


def test_a_new_rule_leaves_what_older_rules_sorted(paths, conn, pattern_id):
    inf = next(file for file in list_files(conn, pattern_id) if file["name"] == "Fox.inf")
    move_file(conn, paths, load_settings(conn), inf["id"], None)
    with transaction(conn):
        conn.execute("UPDATE patterns SET file_sorting_version = 1")

    sort(conn, paths)

    assert places(conn, pattern_id)["Fox.inf"] == (None, "other", None)
    assert get_pattern(conn, pattern_id)["file_sorting_version"] == FILE_SORTING_VERSION
