import hashlib
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from hoopshelf.api.presenters import present_pattern_detail
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import get_job
from hoopshelf.db.migrate import migrate
from hoopshelf.db.patterns import (
    delete_pattern_rows,
    get_pattern,
    list_designs,
    list_files,
    list_images,
)
from hoopshelf.ingest import corrections
from hoopshelf.ingest.corrections import delete_file, move_file, repair_interrupted_corrections
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.pipeline import make_ingest_handler
from hoopshelf.jobs.worker import Worker
from hoopshelf.main import create_app, prepare_storage
from hoopshelf.paths import Paths
from hoopshelf.settings.store import load_settings
from tests.builders.documents import pdf_bytes
from tests.builders.embroidery import embroidery_bytes
from tests.builders.scenarios import (
    autumn_leaves_zip,
    christmas_gnome_zip,
    fox_zip,
    school_alphabet_zip,
)
from tests.builders.zips import ZipBuilder
from tests.conftest import stage_upload

MEASUREMENTS = ("width_mm", "height_mm", "stitch_count", "color_count")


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
def settings(conn):
    return load_settings(conn)


def ingest(paths, conn, zip_path):
    job = stage_upload(paths, conn, zip_path)
    Worker(paths.db_file, {"ingest": make_ingest_handler(paths, IngestLimits())}).run_pending()
    return get_job(conn, job.id).pattern_id


@pytest.fixture
def school(paths, conn, tmp_path):
    return ingest(paths, conn, school_alphabet_zip(tmp_path / "school.zip"))


@pytest.fixture
def fox(paths, conn, tmp_path):
    return ingest(paths, conn, fox_zip(tmp_path / "fox.zip"))


def sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def original_zip(paths, conn, pattern_id):
    pattern = get_pattern(conn, pattern_id)
    return paths.pattern_original_dir(pattern["folder_name"]) / pattern["zip_name"]


def stored_file(paths, conn, file):
    folder_name = get_pattern(conn, file["pattern_id"])["folder_name"]
    return paths.pattern_files_dir(folder_name) / file["stored_path"]


def design_named(conn, pattern_id, name):
    return next(design for design in list_designs(conn, pattern_id) if design["name"] == name)


def file_named(conn, pattern_id, name):
    return next(file for file in list_files(conn, pattern_id) if file["name"] == name)


def file_by_id(conn, file_id):
    return conn.execute("SELECT * FROM files WHERE id = ?", (file_id,)).fetchone()


def design_by_id(conn, design_id):
    return conn.execute("SELECT * FROM designs WHERE id = ?", (design_id,)).fetchone()


def stitch_image_of(conn, design_id):
    return conn.execute(
        "SELECT * FROM images WHERE design_id = ? AND kind = 'stitch'", (design_id,)
    ).fetchone()


def has_derivatives(paths, image):
    return all(
        paths.image_derivative(image["pattern_id"], image["id"], size).is_file()
        for size in ("thumb", "full")
    )


def search_hits(conn, query):
    return [
        row["rowid"]
        for row in conn.execute(
            "SELECT rowid FROM pattern_search WHERE pattern_search MATCH ?", (query,)
        )
    ]


def test_moving_the_misnamed_file_clears_both_flags(paths, conn, settings, school):
    digest = sha256_of(original_zip(paths, conn, school))
    misnamed = design_named(conn, school, "ABC_O")
    misnamed_image = stitch_image_of(conn, misnamed["id"])
    target = design_named(conn, school, "Schul_ABC_O")
    file = file_named(conn, school, "ABC_O.pes")

    assert move_file(conn, paths, settings, file["id"], target["id"]) == school

    detail = present_pattern_detail(conn, school, settings)
    assert len(detail.designs) == 26
    assert detail.needs_look_count == 0
    assert design_by_id(conn, misnamed["id"]) is None
    assert stitch_image_of(conn, misnamed["id"]) is None
    assert not paths.image_derivative(school, misnamed_image["id"], "thumb").exists()
    assert not paths.image_derivative(school, misnamed_image["id"], "full").exists()
    moved = file_by_id(conn, file["id"])
    assert moved["design_id"] == target["id"]
    assert moved["stored_path"] == file["stored_path"]
    assert stored_file(paths, conn, moved).is_file()
    assert design_by_id(conn, target["id"])["preview_source_file_id"] == file["id"]
    assert sha256_of(original_zip(paths, conn, school)) == digest


def test_move_to_other_files_and_back(paths, conn, settings, fox):
    [design] = list_designs(conn, fox)
    exp = file_named(conn, fox, "FX_0423_4x4.exp")

    move_file(conn, paths, settings, exp["id"], None)

    detail = present_pattern_detail(conn, fox, settings)
    assert [file.id for file in detail.other_files] == [exp["id"]]
    assert exp["id"] not in [file.id for file in detail.designs[0].files]

    move_file(conn, paths, settings, exp["id"], design["id"])

    detail = present_pattern_detail(conn, fox, settings)
    assert detail.other_files == []
    assert exp["id"] in [file.id for file in detail.designs[0].files]
    assert file_by_id(conn, exp["id"])["format"] == "EXP"


def test_moving_the_preview_source_redraws(paths, conn, settings, fox):
    [design] = list_designs(conn, fox)
    pes = file_named(conn, fox, "FX_0423_4x4.pes")
    exp = file_named(conn, fox, "FX_0423_4x4.exp")
    assert design["preview_source_file_id"] == pes["id"]
    thumb_before = present_pattern_detail(conn, fox, settings).designs[0].thumb_url

    move_file(conn, paths, settings, pes["id"], None)

    assert design_by_id(conn, design["id"])["preview_source_file_id"] == exp["id"]
    image = stitch_image_of(conn, design["id"])
    assert image["version"] == 2
    assert has_derivatives(paths, image)
    thumb_after = present_pattern_detail(conn, fox, settings).designs[0].thumb_url
    assert thumb_after != thumb_before
    assert all(design_by_id(conn, design["id"])[field] is not None for field in MEASUREMENTS)


def test_cover_follows_when_its_design_disappears(paths, conn, settings, fox):
    [image] = list_images(conn, fox)
    assert get_pattern(conn, fox)["cover_image_id"] == image["id"]

    for file in list_files(conn, fox):
        move_file(conn, paths, settings, file["id"], None)

    assert list_designs(conn, fox) == []
    assert list_images(conn, fox) == []
    assert get_pattern(conn, fox)["cover_image_id"] is None
    assert not paths.image_derivative(fox, image["id"], "thumb").exists()


def test_cover_moves_to_the_next_preview_when_a_photo_is_deleted(paths, conn, settings, school):
    photo = file_named(conn, school, "Schulalphabet_Vorschau.jpg")
    [photo_image] = [image for image in list_images(conn, school) if image["kind"] == "photo"]
    assert get_pattern(conn, school)["cover_image_id"] == photo_image["id"]

    delete_file(conn, paths, settings, photo["id"])

    first_design = list_designs(conn, school)[0]
    cover_id = get_pattern(conn, school)["cover_image_id"]
    assert cover_id == stitch_image_of(conn, first_design["id"])["id"]
    assert photo_image["id"] not in [image["id"] for image in list_images(conn, school)]
    assert not paths.image_derivative(school, photo_image["id"], "thumb").exists()
    assert not paths.image_derivative(school, photo_image["id"], "full").exists()


def test_other_file_can_join_a_design(paths, conn, settings, tmp_path):
    archive = ZipBuilder()
    for fmt in ("exp", "pes"):
        archive.add(f"FX.{fmt}", embroidery_bytes(fmt, seed="FX"))
    archive.add("FX_extra.xyz", b"vendor data")
    pattern_id = ingest(paths, conn, archive.build(tmp_path / "fx.zip"))
    [design] = list_designs(conn, pattern_id)
    extra = file_named(conn, pattern_id, "FX_extra.xyz")
    assert (extra["kind"], extra["format"]) == ("other", None)

    move_file(conn, paths, settings, extra["id"], design["id"])

    joined = file_by_id(conn, extra["id"])
    assert (joined["kind"], joined["format"]) == ("other", "XYZ")
    [design_out] = present_pattern_detail(conn, pattern_id, settings).designs
    assert "XYZ" in [file.format for file in design_out.files]
    assert design_out.needs_look is False

    move_file(conn, paths, settings, extra["id"], None)

    assert (file_by_id(conn, extra["id"])["kind"], file_by_id(conn, extra["id"])["format"]) == (
        "other",
        None,
    )


def test_design_without_a_readable_file_has_no_preview_and_no_measurements(
    paths, conn, settings, tmp_path
):
    archive = ZipBuilder()
    archive.add("FX.pes", embroidery_bytes("pes", seed="FX"))
    archive.add("FX.vip", b"not readable by anyone")
    pattern_id = ingest(paths, conn, archive.build(tmp_path / "fx.zip"))
    [design] = list_designs(conn, pattern_id)
    image = stitch_image_of(conn, design["id"])

    move_file(conn, paths, settings, file_named(conn, pattern_id, "FX.pes")["id"], None)

    refreshed = design_by_id(conn, design["id"])
    assert refreshed["preview_source_file_id"] is None
    assert all(refreshed[field] is None for field in MEASUREMENTS)
    assert stitch_image_of(conn, design["id"]) is None
    assert not paths.image_derivative(pattern_id, image["id"], "thumb").exists()
    assert get_pattern(conn, pattern_id)["cover_image_id"] is None


def test_failed_drawing_keeps_no_preview_and_the_correction_succeeds(
    paths, conn, settings, fox, monkeypatch
):
    [design] = list_designs(conn, fox)
    image = stitch_image_of(conn, design["id"])

    def fail(*args, **kwargs):
        raise RuntimeError("drawing failed")

    monkeypatch.setattr(corrections, "render_stitch_preview", fail)

    move_file(conn, paths, settings, file_named(conn, fox, "FX_0423_4x4.pes")["id"], None)

    assert stitch_image_of(conn, design["id"]) is None
    assert not paths.image_derivative(fox, image["id"], "thumb").exists()
    assert design_by_id(conn, design["id"])["preview_source_file_id"] is not None
    assert get_pattern(conn, fox)["cover_image_id"] is None


def test_a_design_without_preview_gets_the_cover_once_it_has_one(paths, conn, settings, tmp_path):
    archive = ZipBuilder()
    archive.add("FX.vip", b"not readable by anyone")
    archive.add("Loose.pes", embroidery_bytes("pes", seed="Loose"))
    pattern_id = ingest(paths, conn, archive.build(tmp_path / "fx.zip"))
    loose = file_named(conn, pattern_id, "Loose.pes")
    move_file(conn, paths, settings, loose["id"], None)
    assert get_pattern(conn, pattern_id)["cover_image_id"] is None
    [design] = list_designs(conn, pattern_id)

    move_file(conn, paths, settings, loose["id"], design["id"])

    image = stitch_image_of(conn, design["id"])
    assert image["version"] == 1
    assert has_derivatives(paths, image)
    assert get_pattern(conn, pattern_id)["cover_image_id"] == image["id"]


def test_delete_file(paths, conn, settings, fox):
    digest = sha256_of(original_zip(paths, conn, fox))
    exp = file_named(conn, fox, "FX_0423_4x4.exp")
    on_disk = stored_file(paths, conn, exp)

    assert delete_file(conn, paths, settings, exp["id"]) == fox

    assert file_by_id(conn, exp["id"]) is None
    assert not on_disk.exists()
    assert exp["id"] not in [file["id"] for file in list_files(conn, fox)]
    assert sha256_of(original_zip(paths, conn, fox)) == digest


def test_deleting_the_last_file_removes_the_design(paths, conn, settings, fox):
    [design] = list_designs(conn, fox)
    image = stitch_image_of(conn, design["id"])

    for file in list_files(conn, fox):
        delete_file(conn, paths, settings, file["id"])

    assert list_designs(conn, fox) == []
    assert list_files(conn, fox) == []
    assert list_images(conn, fox) == []
    assert get_pattern(conn, fox)["cover_image_id"] is None
    assert not paths.image_derivative(fox, image["id"], "full").exists()


def test_deleting_an_instruction_removes_its_text_from_search(paths, conn, settings, tmp_path):
    archive = ZipBuilder()
    archive.add("FX.pes", embroidery_bytes("pes", seed="FX"))
    archive.add("Anleitung.pdf", pdf_bytes([("Stickanleitung Fuchs", 11)]))
    pattern_id = ingest(paths, conn, archive.build(tmp_path / "fx.zip"))
    assert search_hits(conn, "Stickanleitung") == [pattern_id]

    delete_file(conn, paths, settings, file_named(conn, pattern_id, "Anleitung.pdf")["id"])

    assert search_hits(conn, "Stickanleitung") == []


def test_every_correction_touches_the_pattern(paths, conn, settings, fox):
    before = get_pattern(conn, fox)["updated_at"]

    move_file(conn, paths, settings, file_named(conn, fox, "FX_0423_4x4.exp")["id"], None)

    assert get_pattern(conn, fox)["updated_at"] > before


def test_rejected_move_changes_nothing(paths, conn, settings, school):
    photo = file_named(conn, school, "Schulalphabet_Vorschau.jpg")
    design = list_designs(conn, school)[0]
    before = get_pattern(conn, school)

    with pytest.raises(corrections.FileNotMovable):
        move_file(conn, paths, settings, photo["id"], design["id"])

    assert file_by_id(conn, photo["id"])["design_id"] is None
    assert dict(get_pattern(conn, school)) == dict(before)


def test_file_of_a_busy_pattern_does_not_move(paths, conn, settings, fox):
    with transaction(conn):
        conn.execute("UPDATE patterns SET folder_name = '.job-abc' WHERE id = ?", (fox,))
    exp = file_named(conn, fox, "FX_0423_4x4.exp")

    with pytest.raises(corrections.PatternBusy):
        move_file(conn, paths, settings, exp["id"], None)

    assert file_by_id(conn, exp["id"])["design_id"] is not None


class SimulatedCrash(BaseException):
    """Ends the correction the way a killed process would."""


def assert_write_lock_is_free(db_file):
    other = sqlite3.connect(db_file, isolation_level=None, timeout=0)
    try:
        other.execute("PRAGMA busy_timeout = 0")
        other.execute("BEGIN IMMEDIATE")
        other.execute("ROLLBACK")
    finally:
        other.close()


@pytest.fixture
def lock_checks(paths, monkeypatch):
    """Check that the write lock is free whenever a design is read or drawn."""
    checked = []

    def checking(function):
        def wrapper(*args, **kwargs):
            assert_write_lock_is_free(paths.db_file)
            checked.append(function.__name__)
            return function(*args, **kwargs)

        return wrapper

    monkeypatch.setattr(corrections, "read_design", checking(corrections.read_design))
    monkeypatch.setattr(
        corrections, "render_stitch_preview", checking(corrections.render_stitch_preview)
    )
    return checked


def scratch_files(paths, pattern_id):
    return list(paths.pattern_previews_dir(pattern_id).glob(".*"))


def test_moving_does_not_hold_the_write_lock_while_drawing(
    paths, conn, settings, school, lock_checks
):
    target = design_named(conn, school, "Schul_ABC_O")

    move_file(conn, paths, settings, file_named(conn, school, "ABC_O.pes")["id"], target["id"])

    assert lock_checks == ["read_design", "render_stitch_preview"]
    assert scratch_files(paths, school) == []


def test_deleting_does_not_hold_the_write_lock_while_drawing(
    paths, conn, settings, fox, lock_checks
):
    delete_file(conn, paths, settings, file_named(conn, fox, "FX_0423_4x4.pes")["id"])

    assert lock_checks == ["read_design", "render_stitch_preview"]
    assert scratch_files(paths, fox) == []


@pytest.fixture
def autumn(paths, conn, tmp_path):
    return ingest(paths, conn, autumn_leaves_zip(tmp_path / "autumn.zip"))


def change_during_drawing(paths, monkeypatch, *changes):
    """Run one change on another connection during each drawing, as a parallel request would."""
    pending = list(changes)
    real_render = corrections.render_stitch_preview
    drawn = []

    def render(*args, **kwargs):
        drawn.append(True)
        if pending:
            other = connect(paths.db_file)
            try:
                with transaction(other):
                    pending.pop(0)(other)
            finally:
                other.close()
        return real_render(*args, **kwargs)

    monkeypatch.setattr(corrections, "render_stitch_preview", render)
    return drawn


def move_out_by_hand(file_id):
    def change(other):
        other.execute("UPDATE files SET design_id = NULL WHERE id = ?", (file_id,))

    return change


def move_in_by_hand(file_id, design_id):
    def change(other):
        other.execute("UPDATE files SET design_id = ? WHERE id = ?", (design_id, file_id))

    return change


def test_a_design_that_changes_while_drawn_is_drawn_again(
    paths, conn, settings, autumn, monkeypatch
):
    design = design_named(conn, autumn, "HB_eiche_100")
    pes = file_named(conn, autumn, "HB_eiche_100.pes")
    jef = file_named(conn, autumn, "HB_eiche_100.jef")
    assert design["preview_source_file_id"] == pes["id"]
    drawn = change_during_drawing(paths, monkeypatch, move_out_by_hand(pes["id"]))

    move_file(conn, paths, settings, file_named(conn, autumn, "HB_eiche_100.dst")["id"], None)

    assert len(drawn) == 2
    assert design_by_id(conn, design["id"])["preview_source_file_id"] == jef["id"]
    image = stitch_image_of(conn, design["id"])
    assert image["version"] == 2
    assert has_derivatives(paths, image)
    assert scratch_files(paths, autumn) == []


def test_a_design_that_keeps_changing_keeps_its_preview(paths, conn, settings, autumn, monkeypatch):
    design = design_named(conn, autumn, "HB_eiche_100")
    image = stitch_image_of(conn, design["id"])
    jef = file_named(conn, autumn, "HB_eiche_100.jef")
    dst = file_named(conn, autumn, "HB_eiche_100.dst")
    drawn = change_during_drawing(
        paths,
        monkeypatch,
        move_out_by_hand(jef["id"]),
        move_in_by_hand(jef["id"], design["id"]),
    )

    assert move_file(conn, paths, settings, dst["id"], None) == autumn

    assert len(drawn) == 2
    assert file_by_id(conn, dst["id"])["design_id"] is None
    kept = design_by_id(conn, design["id"])
    assert kept["preview_source_file_id"] == file_named(conn, autumn, "HB_eiche_100.pes")["id"]
    assert all(kept[field] is not None for field in MEASUREMENTS)
    assert stitch_image_of(conn, design["id"])["version"] == image["version"]
    assert has_derivatives(paths, image)
    assert scratch_files(paths, autumn) == []


def delete_pattern_by_hand(pattern_id):
    def change(other):
        delete_pattern_rows(other, pattern_id)

    return change


def test_a_pattern_deleted_while_a_design_is_drawn_ends_the_correction_quietly(
    paths, conn, settings, autumn, monkeypatch
):
    drawn = change_during_drawing(paths, monkeypatch, delete_pattern_by_hand(autumn))

    move_file(conn, paths, settings, file_named(conn, autumn, "HB_eiche_100.dst")["id"], None)

    assert len(drawn) == 1
    assert get_pattern(conn, autumn) is None
    assert scratch_files(paths, autumn) == []


def test_corrections_to_a_missing_pattern_are_not_found(paths, conn):
    with pytest.raises(corrections.PatternNotFound):
        corrections.ensure_pattern_idle(conn, paths, 999)


def test_crash_before_the_preview_is_stored_leaves_a_consistent_design(
    paths, conn, settings, fox, monkeypatch
):
    [design] = list_designs(conn, fox)
    image = stitch_image_of(conn, design["id"])
    pes = file_named(conn, fox, "FX_0423_4x4.pes")

    def crash(*args, **kwargs):
        raise SimulatedCrash

    monkeypatch.setattr(corrections, "refresh_design", crash)

    with pytest.raises(SimulatedCrash):
        move_file(conn, paths, settings, pes["id"], None)

    assert file_by_id(conn, pes["id"])["design_id"] is None
    left = design_by_id(conn, design["id"])
    assert left["preview_source_file_id"] is None
    assert all(left[field] is None for field in MEASUREMENTS)
    assert has_derivatives(paths, stitch_image_of(conn, design["id"]))
    assert stitch_image_of(conn, design["id"])["id"] == image["id"]


def interrupt_moving_the_preview_source(paths, conn, settings, fox, monkeypatch):
    """Move the preview source out of its design; the process stops before the refresh."""

    def crash(*args, **kwargs):
        raise SimulatedCrash

    pes = file_named(conn, fox, "FX_0423_4x4.pes")
    with monkeypatch.context() as patch:
        patch.setattr(corrections, "refresh_design", crash)
        with pytest.raises(SimulatedCrash):
            move_file(conn, paths, settings, pes["id"], None)


@pytest.fixture
def design_reads(monkeypatch):
    """The names of the designs whose embroidery files corrections parse."""
    names = []
    read = corrections.read_design

    def reading(group, *args, **kwargs):
        names.append(group.name)
        return read(group, *args, **kwargs)

    monkeypatch.setattr(corrections, "read_design", reading)
    return names


def refresh_pending(conn, design_id):
    return design_by_id(conn, design_id)["refresh_pending"]


def test_a_correction_marks_its_design_until_the_preview_is_stored(
    paths, conn, settings, fox, monkeypatch
):
    [design] = list_designs(conn, fox)
    pes = file_named(conn, fox, "FX_0423_4x4.pes")
    move_file(conn, paths, settings, pes["id"], None)
    assert refresh_pending(conn, design["id"]) == 0

    def crash(*args, **kwargs):
        raise SimulatedCrash

    monkeypatch.setattr(corrections, "refresh_design", crash)
    with pytest.raises(SimulatedCrash):
        move_file(conn, paths, settings, pes["id"], design["id"])

    assert refresh_pending(conn, design["id"]) == 1


def test_the_start_removes_temporary_previews_and_parses_no_design(
    paths, conn, settings, fox, monkeypatch, design_reads
):
    [design] = list_designs(conn, fox)
    image = stitch_image_of(conn, design["id"])
    interrupt_moving_the_preview_source(paths, conn, settings, fox, monkeypatch)
    previews = paths.pattern_previews_dir(fox)
    for temporary in (
        previews / f".design-{design['id']}-0123456789abcdef-thumb.webp",
        previews / f".image-{image['id']}-full.webp.0123456789abcdef.tmp",
    ):
        temporary.write_bytes(b"half written")
    (previews / ".scratch").mkdir()
    design_reads.clear()

    prepare_storage(paths)

    assert design_reads == []
    assert [path.name for path in scratch_files(paths, fox)] == [".scratch"]
    assert refresh_pending(conn, design["id"]) == 1


def test_a_half_done_correction_is_repaired_exactly_once(
    paths, conn, settings, fox, monkeypatch, design_reads
):
    [design] = list_designs(conn, fox)
    image = stitch_image_of(conn, design["id"])
    interrupt_moving_the_preview_source(paths, conn, settings, fox, monkeypatch)
    design_reads.clear()

    repair_interrupted_corrections(conn, paths, settings)

    repaired = design_by_id(conn, design["id"])
    assert repaired["preview_source_file_id"] == file_named(conn, fox, "FX_0423_4x4.exp")["id"]
    assert all(repaired[field] is not None for field in MEASUREMENTS)
    assert repaired["refresh_pending"] == 0
    assert stitch_image_of(conn, design["id"])["version"] == image["version"] + 1
    assert has_derivatives(paths, stitch_image_of(conn, design["id"]))
    assert design_reads == [design["name"]]

    repair_interrupted_corrections(conn, paths, settings)

    assert design_reads == [design["name"]]


def test_a_design_unreadable_at_ingest_is_never_repaired(
    paths, conn, settings, tmp_path, design_reads
):
    archive = ZipBuilder()
    archive.add("FX.vip", b"not readable by anyone")
    pattern_id = ingest(paths, conn, archive.build(tmp_path / "fx.zip"))
    [design] = list_designs(conn, pattern_id)
    assert design["preview_source_file_id"] is None

    repair_interrupted_corrections(conn, paths, settings)

    assert refresh_pending(conn, design["id"]) == 0
    assert design_reads == []


def test_a_repair_the_process_dies_in_is_not_tried_again(
    paths, conn, settings, fox, monkeypatch, design_reads
):
    [design] = list_designs(conn, fox)
    interrupt_moving_the_preview_source(paths, conn, settings, fox, monkeypatch)

    def die(*args, **kwargs):
        raise SimulatedCrash

    with monkeypatch.context() as patch:
        patch.setattr(corrections, "refresh_design", die)
        with pytest.raises(SimulatedCrash):
            repair_interrupted_corrections(conn, paths, settings)
    design_reads.clear()

    repair_interrupted_corrections(conn, paths, settings)

    assert refresh_pending(conn, design["id"]) == 0
    assert design_reads == []


def mark_for_refresh(conn, design_ids):
    with transaction(conn):
        conn.executemany(
            "UPDATE designs SET refresh_pending = 1 WHERE id = ?", [(i,) for i in design_ids]
        )


def test_a_repair_that_raises_moves_on_to_the_next_design(
    paths, conn, settings, school, monkeypatch
):
    design_ids = [design["id"] for design in list_designs(conn, school)][:3]
    mark_for_refresh(conn, design_ids)
    attempted = []

    def fail_first(conn, paths, settings, design_id):
        attempted.append(design_id)
        if len(attempted) == 1:
            raise OSError("the parser gave up")

    monkeypatch.setattr(corrections, "refresh_design", fail_first)

    repair_interrupted_corrections(conn, paths, settings)

    assert attempted == design_ids
    assert [refresh_pending(conn, design_id) for design_id in design_ids] == [0, 0, 0]


def test_one_repair_run_is_bounded_by_count_and_time(paths, conn, settings, school, monkeypatch):
    design_ids = [design["id"] for design in list_designs(conn, school)][:3]
    mark_for_refresh(conn, design_ids)
    attempted = []
    monkeypatch.setattr(
        corrections,
        "refresh_design",
        lambda conn, paths, settings, design_id: attempted.append(design_id),
    )

    monkeypatch.setattr(corrections, "REPAIR_MAX_SECONDS", 0)
    repair_interrupted_corrections(conn, paths, settings)
    assert attempted == []

    monkeypatch.setattr(corrections, "REPAIR_MAX_SECONDS", 60)
    monkeypatch.setattr(corrections, "REPAIR_MAX_DESIGNS", 2)
    repair_interrupted_corrections(conn, paths, settings)
    assert attempted == design_ids[:2]
    assert refresh_pending(conn, design_ids[2]) == 1


def test_the_repair_leaves_a_design_alone_while_a_job_works_on_its_pattern(
    paths, conn, settings, fox, monkeypatch, design_reads
):
    [design] = list_designs(conn, fox)
    interrupt_moving_the_preview_source(paths, conn, settings, fox, monkeypatch)
    with transaction(conn):
        conn.execute("UPDATE jobs SET state = 'queued' WHERE pattern_id = ?", (fox,))
        conn.execute(
            "UPDATE jobs SET steps = json_set(steps, '$[4].state', 'pending') WHERE pattern_id = ?",
            (fox,),
        )
    design_reads.clear()

    repair_interrupted_corrections(conn, paths, settings)

    assert design_reads == []
    assert refresh_pending(conn, design["id"]) == 1


def test_a_repair_that_raises_stops_neither_the_start_nor_the_worker(
    config, paths, conn, settings, fox, tmp_path, monkeypatch
):
    [design] = list_designs(conn, fox)
    interrupt_moving_the_preview_source(paths, conn, settings, fox, monkeypatch)

    def fail(*args, **kwargs):
        raise RuntimeError("the repair blew up")

    monkeypatch.setattr(corrections, "repair_interrupted_corrections", fail)
    zip_bytes = christmas_gnome_zip(tmp_path / "gnome.zip").read_bytes()
    app = create_app(config)
    with TestClient(app, headers={"X-Hoopshelf-Request": "1"}) as client:
        app.state.correction_repair.join(10)
        assert not app.state.correction_repair.is_alive()
        upload = client.post("/api/uploads", params={"filename": "gnome.zip"}, content=zip_bytes)
        assert upload.status_code == 202, upload.json()
        job_url = f"/api/uploads/{upload.json()['job']['id']}"
        deadline = time.monotonic() + 30
        while client.get(job_url).json()["state"] != "done" and time.monotonic() < deadline:
            time.sleep(0.1)

        assert client.get(job_url).json()["state"] == "done"
    assert refresh_pending(conn, design["id"]) == 1


def test_deleting_the_last_file_of_a_folder_removes_the_folder(paths, conn, settings, tmp_path):
    pattern_id = ingest(paths, conn, christmas_gnome_zip(tmp_path / "gnome.zip"))
    hus_files = [file for file in list_files(conn, pattern_id) if file["format"] == "HUS"]
    folder = stored_file(paths, conn, hus_files[0]).parent
    assert folder.is_dir()

    for file in hus_files:
        delete_file(conn, paths, settings, file["id"])

    assert not folder.exists()
    assert folder.parent.is_dir()
