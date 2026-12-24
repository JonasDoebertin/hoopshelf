import hashlib
import random
import stat
from collections import Counter

import pytest

from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import (
    JobAbandoned,
    claim_next_job,
    fail_job,
    get_job,
    is_pattern_busy,
    requeue_interrupted,
)
from hoopshelf.db.migrate import migrate
from hoopshelf.db.patterns import (
    get_pattern,
    list_designs,
    list_files,
    list_images,
    list_pdfs_with_outdated_page_preview,
)
from hoopshelf.ingest import library, pipeline
from hoopshelf.ingest.duplicates import find_matching_files
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.pipeline import make_ingest_handler
from hoopshelf.jobs.worker import Worker
from hoopshelf.paths import Paths
from hoopshelf.previews.pdf_page import PAGE_DRAWING_VERSION
from hoopshelf.search.index import reindex_pattern
from hoopshelf.settings.store import save_settings
from tests.builders.documents import pdf_bytes
from tests.builders.embroidery import embroidery_bytes
from tests.builders.scenarios import (
    autumn_leaves_zip,
    christmas_gnome_zip,
    fox_zip,
    herbst_basics_zip,
)
from tests.builders.zips import ZipBuilder
from tests.conftest import stage_upload

AUTUMN_TITLE = "Herbstblätter – Autumn Leaves Set"
MEASUREMENTS = ("width_mm", "height_mm", "stitch_count", "color_count")


class SimulatedCrash(BaseException):
    """Ends the handler the way a killed process would: nothing records the failure."""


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


def make_handler(paths):
    return make_ingest_handler(paths, IngestLimits())


def run_worker(paths):
    Worker(paths.db_file, {"ingest": make_handler(paths)}).run_pending()


def ingest(paths, conn, zip_path, filename=None):
    job = stage_upload(paths, conn, zip_path, filename)
    run_worker(paths)
    return get_job(conn, job.id)


def restart(paths, conn):
    """Start up again as the app does: reconcile folders, requeue, then work."""
    library.reconcile_folders(paths, conn)
    with transaction(conn):
        requeue_interrupted(conn)
    run_worker(paths)


def crash_handler_on_move(paths, conn, monkeypatch, moves_before_crash):
    move = library._move_if_present
    moves = []

    def crash_after_moves(source, target):
        if len(moves) == moves_before_crash:
            raise SimulatedCrash
        moves.append(source)
        move(source, target)

    with monkeypatch.context() as patch:
        patch.setattr(library, "_move_if_present", crash_after_moves)
        with transaction(conn):
            claimed = claim_next_job(conn)
        with pytest.raises(SimulatedCrash):
            make_handler(paths)(conn, claimed)


def step_details(job):
    return {step.key: step.detail for step in job.steps}


def files_of(conn, pattern_id, design_id):
    return [file for file in list_files(conn, pattern_id) if file["design_id"] == design_id]


def images_of_kind(conn, pattern_id, kind):
    return [image for image in list_images(conn, pattern_id) if image["kind"] == kind]


def pattern_count(conn):
    return conn.execute("SELECT count(*) FROM patterns").fetchone()[0]


def sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_autumn_leaves(paths, conn, tmp_path):
    archive = autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip")

    job = ingest(paths, conn, archive)

    assert job.state == "done"
    pattern = get_pattern(conn, job.pattern_id)
    assert (pattern["title"], pattern["title_suggestion_source"]) == (AUTUMN_TITLE, "pdf_heading")
    assert pattern["status"] == "to_review"
    designs = list_designs(conn, job.pattern_id)
    assert len(designs) == 6
    for design in designs:
        assert len(files_of(conn, job.pattern_id, design["id"])) == 4
        assert all(design[field] is not None for field in MEASUREMENTS)
        assert design["preview_source_file_id"] is not None
    images = list_images(conn, job.pattern_id)
    assert Counter(image["kind"] for image in images) == {"photo": 1, "stitch": 6}
    for image in images:
        for size in ("thumb", "full"):
            assert paths.image_derivative(job.pattern_id, image["id"], size).is_file()
    (photo,) = images_of_kind(conn, job.pattern_id, "photo")
    assert pattern["cover_image_id"] == photo["id"]
    files = list_files(conn, job.pattern_id)
    (pdf,) = [file for file in files if file["kind"] == "instruction"]
    assert "Leinen" in pdf["extracted_text"]
    assert pdf["heading"] == AUTUMN_TITLE
    assert pdf["page_count"] == 1
    assert [file["kind"] for file in files].count("other") == 1
    folder = paths.pattern_dir(f"{AUTUMN_TITLE} (1)")
    assert pattern["folder_name"] == folder.name
    assert all((folder / "files" / file["stored_path"]).is_file() for file in files)
    original = folder / "original" / "Herbstblaetter_2026.zip"
    assert sha256_of(original) == sha256_of(archive)
    assert stat.S_IMODE(original.stat().st_mode) == 0o444
    assert list(paths.incoming_dir.iterdir()) == []
    details = step_details(job)
    assert details["unpacking"] == {"file_count": 27}
    assert details["reading_designs"] == {"design_count": 6, "format_count": 4}
    assert details["drawing_previews"] == {"done": 6, "total": 6}
    assert all(step.state == "done" for step in job.steps)
    assert job.result == {
        "title": AUTUMN_TITLE,
        "design_count": 6,
        "format_count": 4,
        "has_duplicate_files": False,
    }


def test_fox_has_no_photo(paths, conn, tmp_path):
    job = ingest(paths, conn, fox_zip(tmp_path / "FX_0423_4x4.zip"))

    pattern = get_pattern(conn, job.pattern_id)
    assert (pattern["title"], pattern["title_suggestion_source"]) == ("FX 0423 4x4", "zip_name")
    (stitch,) = images_of_kind(conn, job.pattern_id, "stitch")
    assert pattern["cover_image_id"] == stitch["id"]


def test_nested_format_archives(paths, conn, tmp_path):
    job = ingest(paths, conn, christmas_gnome_zip(tmp_path / "Weihnachtswichtel.zip"))

    designs = list_designs(conn, job.pattern_id)
    assert len(designs) == 2
    assert [len(files_of(conn, job.pattern_id, design["id"])) for design in designs] == [3, 3]


def test_damaged_embroidery_file(paths, conn, tmp_path):
    archive = (
        ZipBuilder()
        .add("A.pes", random.Random(0).randbytes(4096))
        .add("B.pes", embroidery_bytes("pes"))
        .build(tmp_path / "damaged.zip")
    )

    job = ingest(paths, conn, archive)

    assert job.state == "done"
    damaged, valid = list_designs(conn, job.pattern_id)
    assert (damaged["name"], valid["name"]) == ("A", "B")
    assert all(damaged[field] is None for field in MEASUREMENTS)
    assert all(valid[field] is not None for field in MEASUREMENTS)
    stitched = [image["design_id"] for image in images_of_kind(conn, job.pattern_id, "stitch")]
    assert stitched == [valid["id"]]


def test_unreadable_format(paths, conn, tmp_path):
    archive = ZipBuilder().add("x.art", b"ART design data").build(tmp_path / "art.zip")

    job = ingest(paths, conn, archive)

    assert job.state == "done"
    (design,) = list_designs(conn, job.pattern_id)
    assert len(files_of(conn, job.pattern_id, design["id"])) == 1
    assert list_images(conn, job.pattern_id) == []


def test_zip_without_embroidery_files(paths, conn, tmp_path):
    archive = (
        ZipBuilder()
        .add("Anleitung.pdf", pdf_bytes([("Kissen", 24), ("Text", 11), ("Text", 11)]))
        .add("Lies_mich.txt", b"Read me.\n")
        .build(tmp_path / "docs.zip")
    )

    job = ingest(paths, conn, archive)

    assert job.state == "done"
    assert list_designs(conn, job.pattern_id) == []
    kinds = Counter(file["kind"] for file in list_files(conn, job.pattern_id))
    assert kinds == {"instruction": 1, "other": 1}
    assert get_pattern(conn, job.pattern_id)["cover_image_id"] is None
    assert step_details(job)["drawing_previews"] == {"done": 0, "total": 0}


def test_lone_surrogates_in_instructions_do_not_fail_the_upload(paths, conn, tmp_path):
    lines = [("Kissen X Set", 24), ("Garn X Farben", 11), ("Garn X Farben", 11)]
    archive = (
        ZipBuilder()
        .add("Anleitung.pdf", pdf_bytes(lines, to_unicode={"X": "D83D"}))
        .build(tmp_path / "kissen.zip")
    )

    job = ingest(paths, conn, archive)

    assert job.state == "done"
    assert get_pattern(conn, job.pattern_id)["title"] == "Kissen \ufffd Set"
    [instruction] = list_files(conn, job.pattern_id)
    assert "Garn \ufffd Farben" in instruction["extracted_text"]


def test_rejected_archive_leaves_nothing(paths, conn, tmp_path):
    archive = ZipBuilder().add("../evil.pes", b"x").build(tmp_path / "evil.zip")

    job = ingest(paths, conn, archive)

    assert job.state == "failed"
    assert job.error["code"] == "unsafe_path"
    assert pattern_count(conn) == 0
    assert list(paths.incoming_dir.iterdir()) == []


def test_unexpected_error_before_the_pattern_exists_leaves_nothing(
    paths, conn, tmp_path, monkeypatch
):
    def fail(files):
        raise RuntimeError("boom")

    monkeypatch.setattr(pipeline, "classify_unpacked", fail)

    job = ingest(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))

    assert job.state == "failed"
    assert job.error["code"] == "internal_error"
    assert pattern_count(conn) == 0
    assert list(paths.incoming_dir.iterdir()) == []


def test_job_abandoned_while_unpacking_stops_and_leaves_nothing(paths, conn, tmp_path, monkeypatch):
    job = stage_upload(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))
    unpack = pipeline.unpack_zip
    checks = []

    def time_out_after_the_first_entry(zip_path, target_dir, limits, checkpoint):
        def check() -> None:
            checks.append(1)
            if len(checks) == 2:
                with transaction(conn):
                    fail_job(conn, job.id, "timed_out")
            checkpoint()

        return unpack(zip_path, target_dir, limits, checkpoint=check)

    monkeypatch.setattr(pipeline, "unpack_zip", time_out_after_the_first_entry)
    with transaction(conn):
        claimed = claim_next_job(conn)

    with pytest.raises(JobAbandoned):
        make_handler(paths)(conn, claimed)

    assert len(checks) == 2
    assert pattern_count(conn) == 0
    assert list(paths.incoming_dir.iterdir()) == []


def test_restart_before_the_pattern_exists(paths, conn, tmp_path):
    job = stage_upload(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))
    with transaction(conn):
        claim_next_job(conn)
    half_filled = paths.incoming_unpack_dir(job.id)
    half_filled.mkdir()
    (half_filled / "HB_eiche_100.exp").write_bytes(b"partial")

    restart(paths, conn)

    job = get_job(conn, job.id)
    assert job.state == "done"
    assert pattern_count(conn) == 1
    assert len(list_files(conn, job.pattern_id)) == 27
    assert len(list_images(conn, job.pattern_id)) == 7
    assert list(paths.incoming_dir.iterdir()) == []


@pytest.mark.parametrize("moves_before_crash", [0, 1])
def test_restart_after_the_pattern_exists(paths, conn, tmp_path, monkeypatch, moves_before_crash):
    archive = autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip")
    job = stage_upload(paths, conn, archive)
    crash_handler_on_move(paths, conn, monkeypatch, moves_before_crash)
    assert get_job(conn, job.id).pattern_id is not None

    restart(paths, conn)

    job = get_job(conn, job.id)
    assert job.state == "done"
    assert pattern_count(conn) == 1
    files_dir = paths.pattern_files_dir(get_pattern(conn, job.pattern_id)["folder_name"])
    files = list_files(conn, job.pattern_id)
    assert len(files) == 27
    assert all((files_dir / file["stored_path"]).is_file() for file in files)
    assert len(list_images(conn, job.pattern_id)) == 7
    pattern = get_pattern(conn, job.pattern_id)
    original = paths.pattern_original_dir(pattern["folder_name"]) / pattern["zip_name"]
    assert sha256_of(original) == sha256_of(archive)
    assert list(paths.incoming_dir.iterdir()) == []


def test_pattern_has_a_cover_as_soon_as_its_first_image_is_drawn(
    paths, conn, tmp_path, monkeypatch
):
    job = stage_upload(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))
    write = pipeline.write_derivatives
    written = []

    def fail_on_third_image(source, thumb, full):
        if len(written) == 2:
            raise RuntimeError("decoder crashed")
        written.append(thumb)
        return write(source, thumb, full)

    monkeypatch.setattr(pipeline, "write_derivatives", fail_on_third_image)
    run_worker(paths)

    job = get_job(conn, job.id)
    assert job.state == "failed"
    pattern = get_pattern(conn, job.pattern_id)
    first_image = list_images(conn, job.pattern_id)[0]
    assert pattern["cover_image_id"] == first_image["id"]
    assert paths.image_derivative(job.pattern_id, first_image["id"], "thumb") == written[0]


def test_restart_while_drawing_previews_draws_them_again(paths, conn, tmp_path, monkeypatch):
    job = stage_upload(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))
    write = pipeline.write_derivatives
    written = []

    def crash_on_third_image(source, thumb, full):
        if len(written) == 2:
            raise SimulatedCrash
        written.append(source)
        return write(source, thumb, full)

    with monkeypatch.context() as patch:
        patch.setattr(pipeline, "write_derivatives", crash_on_third_image)
        with transaction(conn):
            claimed = claim_next_job(conn)
        with pytest.raises(SimulatedCrash):
            make_handler(paths)(conn, claimed)
    assert len(list_images(conn, get_job(conn, job.id).pattern_id)) == 3

    restart(paths, conn)

    job = get_job(conn, job.id)
    assert job.state == "done"
    images = list_images(conn, job.pattern_id)
    assert len(images) == 7
    derivatives = {path.name for path in paths.pattern_previews_dir(job.pattern_id).iterdir()}
    page_previews = {
        f"page-{file['id']}.webp"
        for file in list_files(conn, job.pattern_id)
        if file["page_preview_width_px"]
    }
    assert len(page_previews) == 1
    assert derivatives == page_previews | {
        f"image-{image['id']}-{size}.webp" for image in images for size in ("thumb", "full")
    }


def test_failure_after_the_pattern_exists_keeps_the_pattern(paths, conn, tmp_path, monkeypatch):
    def broken_renderer(*_args, **_kwargs):
        raise RuntimeError("renderer broke")

    monkeypatch.setattr(pipeline, "draw_stitch_preview", broken_renderer)

    job = ingest(paths, conn, fox_zip(tmp_path / "FX_0423_4x4.zip"))

    assert job.state == "failed"
    assert job.error["code"] == "internal_error"
    assert get_pattern(conn, job.pattern_id)["status"] == "to_review"
    index_rows = conn.execute("SELECT rowid, title FROM pattern_search").fetchall()
    assert [tuple(row) for row in index_rows] == [(job.pattern_id, "FX 0423 4x4")]


def test_unusable_upload_name_stores_the_zip_under_a_plain_name(paths, conn, tmp_path):
    job = ingest(paths, conn, fox_zip(tmp_path / ".fox.zip"))

    pattern = get_pattern(conn, job.pattern_id)
    assert pattern["zip_name"] == "pattern.zip"
    assert (paths.pattern_original_dir(pattern["folder_name"]) / "pattern.zip").is_file()
    assert (pattern["title"], pattern["title_suggestion_detail"]) == ("Fox", ".fox.zip")


def test_overlong_upload_name_stores_the_zip_under_a_plain_name(paths, conn, tmp_path):
    archive = fox_zip(tmp_path / "fox.zip")

    job = ingest(paths, conn, archive, filename="a" * 300 + ".zip")

    assert job.state == "done"
    pattern = get_pattern(conn, job.pattern_id)
    original = paths.pattern_original_dir(pattern["folder_name"]) / "pattern.zip"
    assert sha256_of(original) == sha256_of(archive)
    assert pattern["title_suggestion_detail"] == "a" * 300 + ".zip"


def test_staging_left_by_a_failed_move_is_completed_at_startup(paths, conn, tmp_path, monkeypatch):
    archive = autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip")

    def failing_move(_source, _target):
        raise OSError("disk unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(library, "_move_if_present", failing_move)
        job = ingest(paths, conn, archive)
    assert (job.state, job.error["code"]) == ("failed", "internal_error")

    library.reconcile_folders(paths, conn)

    pattern = get_pattern(conn, job.pattern_id)
    original = paths.pattern_original_dir(pattern["folder_name"]) / pattern["zip_name"]
    assert sha256_of(original) == sha256_of(archive)
    files_dir = paths.pattern_files_dir(pattern["folder_name"])
    files = list_files(conn, job.pattern_id)
    assert all((files_dir / file["stored_path"]).is_file() for file in files)
    assert list(paths.incoming_dir.iterdir()) == []


def test_matching_files_are_found(paths, conn, tmp_path):
    first = ingest(paths, conn, herbst_basics_zip(tmp_path / "Herbst_Basics.zip"))

    second = ingest(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))

    assert first.result["has_duplicate_files"] is False
    assert step_details(second)["checking_duplicates"] == {
        "matching_file_count": 4,
        "pattern_count": 1,
    }
    assert second.result["has_duplicate_files"] is True
    matches = find_matching_files(conn, second.pattern_id)
    assert len(matches) == 4
    assert {match.other_pattern_id for match in matches} == {first.pattern_id}


def test_index_row(paths, conn, tmp_path):
    job = ingest(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))

    for term in ("leinen", "eiche"):
        rows = conn.execute(
            "SELECT rowid FROM pattern_search WHERE pattern_search MATCH ?", (f'"{term}"*',)
        ).fetchall()
        assert [row[0] for row in rows] == [job.pattern_id]
    with transaction(conn):
        reindex_pattern(conn, job.pattern_id)
    assert conn.execute("SELECT count(*) FROM pattern_search").fetchone()[0] == 1


def test_abandoned_job_stops_before_its_next_write(paths, conn, tmp_path, monkeypatch):
    job = stage_upload(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))
    render = pipeline.draw_stitch_preview
    rendered = []

    def time_out_while_rendering(embroidery):
        rendered.append(embroidery)
        with transaction(conn):
            fail_job(conn, job.id, "timed_out")
        return render(embroidery)

    monkeypatch.setattr(pipeline, "draw_stitch_preview", time_out_while_rendering)
    with transaction(conn):
        claimed = claim_next_job(conn)

    with pytest.raises(JobAbandoned):
        make_handler(paths)(conn, claimed)

    assert len(rendered) == 1
    assert list_images(conn, get_job(conn, job.id).pattern_id) == []


def crash(*args, **kwargs):
    raise SimulatedCrash


def stop_in_the_ai_step(paths, conn, monkeypatch, zip_path):
    """Run an upload with the AI step until the process stops while it queues the request."""
    with transaction(conn):
        save_settings(conn, {"ai_enabled": True, "ai_endpoint_url": "http://127.0.0.1:9/v1"})
    staged = stage_upload(paths, conn, zip_path)
    with transaction(conn):
        conn.execute(
            "UPDATE jobs SET steps = json_insert(steps, '$[#]', json(?)) WHERE id = ?",
            ('{"key": "ai_suggestions", "state": "pending", "detail": {}}', staged.id),
        )
    with monkeypatch.context() as patch:
        patch.setattr(pipeline, "create_job", crash)
        with transaction(conn):
            claimed = claim_next_job(conn)
        with pytest.raises(SimulatedCrash):
            make_handler(paths)(conn, claimed)
    with transaction(conn):
        requeue_interrupted(conn)
    return staged.id


def test_a_resumed_ingest_waiting_only_for_suggestions_leaves_its_pattern_alone(
    paths, conn, tmp_path, monkeypatch
):
    job_id = stop_in_the_ai_step(paths, conn, monkeypatch, fox_zip(tmp_path / "fox.zip"))
    pattern_id = get_job(conn, job_id).pattern_id
    images = [image["id"] for image in list_images(conn, pattern_id)]
    monkeypatch.setattr(pipeline, "finalize_pattern_folder", crash)
    monkeypatch.setattr(pipeline, "delete_images", crash)
    monkeypatch.setattr(pipeline, "find_matching_files", crash)
    assert not is_pattern_busy(conn, pattern_id)
    with transaction(conn):
        claimed = claim_next_job(conn)
    assert not is_pattern_busy(conn, pattern_id)

    result = make_handler(paths)(conn, claimed)

    assert result["design_count"] == 1
    assert result["has_duplicate_files"] is False
    assert [image["id"] for image in list_images(conn, pattern_id)] == images
    assert step_details(get_job(conn, job_id)) == step_details(claimed)
    assert {step.state for step in get_job(conn, job_id).steps} == {"done"}


def test_a_resumed_ingest_still_reports_the_matching_files_it_found(
    paths, conn, tmp_path, monkeypatch
):
    ingest(paths, conn, herbst_basics_zip(tmp_path / "Herbst_Basics.zip"))
    job_id = stop_in_the_ai_step(
        paths, conn, monkeypatch, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip")
    )

    run_worker(paths)

    job = get_job(conn, job_id)
    assert job.state == "done"
    assert job.result["has_duplicate_files"] is True


def test_pdf_pages_that_take_too_long_wait_for_the_next_start(paths, conn, tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "MAX_PDF_PAGES_SECONDS", 0)
    job = stage_upload(paths, conn, autumn_leaves_zip(tmp_path / "Herbstblaetter_2026.zip"))

    run_worker(paths)

    job = get_job(conn, job.id)
    assert job.state == "done"
    assert list_pdfs_with_outdated_page_preview(conn, PAGE_DRAWING_VERSION) == [
        file["id"] for file in list_files(conn, job.pattern_id) if file["name"].endswith(".pdf")
    ]
