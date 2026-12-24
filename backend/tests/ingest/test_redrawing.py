import threading

import pytest
from fastapi.testclient import TestClient

from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import get_job
from hoopshelf.db.migrate import migrate
from hoopshelf.db.patterns import (
    bump_image_version,
    get_pattern,
    get_stitch_image,
    list_designs,
    list_files,
)
from hoopshelf.ingest import redrawing
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.pipeline import make_ingest_handler
from hoopshelf.ingest.redrawing import redraw_outdated_previews
from hoopshelf.jobs.worker import Worker
from hoopshelf.main import create_app
from hoopshelf.paths import Paths
from hoopshelf.previews.embroidery import STITCH_DRAWING_VERSION
from tests.builders.scenarios import fox_zip, school_alphabet_zip
from tests.conftest import stage_upload

OLD_PICTURE = b"drawn by an older version"


class SimulatedCrash(BaseException):
    pass


@pytest.fixture
def paths(config):
    paths = Paths(config)
    paths.ensure_directories()
    return paths


@pytest.fixture
def conn(paths):
    connection = connect(paths.db_file)
    migrate(connection)
    yield connection
    connection.close()


@pytest.fixture
def fox(paths, conn, tmp_path):
    return ingest_outdated(paths, conn, fox_zip(tmp_path / "fox.zip"))


@pytest.fixture
def school(paths, conn, tmp_path):
    return ingest_outdated(paths, conn, school_alphabet_zip(tmp_path / "school.zip"))


@pytest.fixture
def loaded(monkeypatch):
    """The files the redrawing parsed, in order."""
    names = []
    load_pattern = redrawing.load_pattern

    def recording(path):
        names.append(path.name)
        return load_pattern(path)

    monkeypatch.setattr(redrawing, "load_pattern", recording)
    return names


def ingest_outdated(paths, conn, zip_path):
    job = stage_upload(paths, conn, zip_path)
    Worker(paths.db_file, {"ingest": make_ingest_handler(paths, IngestLimits())}).run_pending()
    pattern_id = get_job(conn, job.id).pattern_id
    for image in stitch_images(conn, pattern_id):
        assert image["drawing_version"] == STITCH_DRAWING_VERSION
        for size in ("thumb", "full"):
            paths.image_derivative(pattern_id, image["id"], size).write_bytes(OLD_PICTURE)
    with transaction(conn):
        conn.execute("UPDATE images SET drawing_version = 1")
    return pattern_id


def stitch_images(conn, pattern_id):
    images = (get_stitch_image(conn, design["id"]) for design in list_designs(conn, pattern_id))
    return [image for image in images if image is not None]


def shows_old_picture(paths, image):
    return paths.image_derivative(image["pattern_id"], image["id"], "full").read_bytes() == (
        OLD_PICTURE
    )


def redraw(conn, paths, stop_event=None):
    redraw_outdated_previews(conn, paths, stop_event or threading.Event())


def test_outdated_previews_are_redrawn_once(paths, conn, school, loaded):
    before = stitch_images(conn, school)

    redraw(conn, paths)

    after = stitch_images(conn, school)
    assert [image["id"] for image in after] == [image["id"] for image in before]
    assert [image["version"] for image in after] == [image["version"] + 1 for image in before]
    assert {image["drawing_version"] for image in after} == {STITCH_DRAWING_VERSION}
    assert not any(shows_old_picture(paths, image) for image in after)
    assert len(loaded) == len(before)

    redraw(conn, paths)

    assert len(loaded) == len(before)


def test_redrawing_changes_nothing_but_the_pictures(paths, conn, fox):
    pattern, designs = get_pattern(conn, fox), list_designs(conn, fox)

    redraw(conn, paths)

    assert tuple(get_pattern(conn, fox)) == tuple(pattern)
    assert [tuple(d) for d in list_designs(conn, fox)] == [tuple(d) for d in designs]
    assert not list(paths.pattern_previews_dir(fox).glob(".*"))


def test_an_unreadable_file_keeps_its_old_preview_and_is_parsed_once(paths, conn, fox, loaded):
    folder = paths.pattern_files_dir(get_pattern(conn, fox)["folder_name"])
    for file in list_files(conn, fox):
        (folder / file["stored_path"]).write_bytes(b"damaged since the upload")
    [image] = stitch_images(conn, fox)

    redraw(conn, paths)
    redraw(conn, paths)

    assert shows_old_picture(paths, image)
    assert get_stitch_image(conn, image["design_id"])["version"] == image["version"]
    assert len(loaded) == 1


def test_a_file_the_process_dies_on_is_not_parsed_again(paths, conn, fox, monkeypatch):
    def die(path):
        raise SimulatedCrash

    with monkeypatch.context() as patch:
        patch.setattr(redrawing, "load_pattern", die)
        with pytest.raises(SimulatedCrash):
            redraw(conn, paths)
        redraw(conn, paths)


def test_one_failing_design_does_not_stop_the_others(paths, conn, school, monkeypatch):
    images = stitch_images(conn, school)
    load_pattern, calls = redrawing.load_pattern, []

    def fail_first(path):
        calls.append(path)
        if len(calls) == 1:
            raise OSError("the disk hiccuped")
        return load_pattern(path)

    monkeypatch.setattr(redrawing, "load_pattern", fail_first)

    redraw(conn, paths)

    old = [shows_old_picture(paths, image) for image in images]
    assert old.count(True) == 1


def test_a_pattern_a_job_works_on_waits_for_the_next_start(paths, conn, fox, loaded):
    with transaction(conn):
        conn.execute(
            "UPDATE jobs SET state = 'queued',"
            " steps = json_set(steps, '$[4].state', 'pending') WHERE pattern_id = ?",
            (fox,),
        )

    redraw(conn, paths)

    [image] = stitch_images(conn, fox)
    assert loaded == []
    assert image["drawing_version"] == 1


def test_a_preview_corrected_meanwhile_is_left_alone(paths, conn, fox, monkeypatch):
    [image] = stitch_images(conn, fox)
    draw_derivatives = redrawing.draw_derivatives

    def draw_while_a_correction_lands(*args):
        with transaction(conn):
            bump_image_version(conn, image["id"], drawing_version=STITCH_DRAWING_VERSION)
        return draw_derivatives(*args)

    monkeypatch.setattr(redrawing, "draw_derivatives", draw_while_a_correction_lands)

    redraw(conn, paths)

    assert shows_old_picture(paths, image)
    assert get_stitch_image(conn, image["design_id"])["version"] == image["version"] + 1
    assert not list(paths.pattern_previews_dir(fox).glob(".*"))


def test_a_stopped_run_leaves_the_rest_for_the_next_start(paths, conn, school, loaded):
    stop_event = threading.Event()
    stop_event.set()

    redraw(conn, paths, stop_event)

    assert loaded == []
    assert {image["drawing_version"] for image in stitch_images(conn, school)} == {1}


def test_the_app_redraws_outdated_previews_after_the_start(config, paths, conn, fox):
    app = create_app(config)
    with TestClient(app):
        app.state.preview_redrawing.join(10)

    [image] = stitch_images(conn, fox)
    assert image["drawing_version"] == STITCH_DRAWING_VERSION
    assert not shows_old_picture(paths, image)
