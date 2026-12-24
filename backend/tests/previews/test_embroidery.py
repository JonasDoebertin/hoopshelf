import io
import math
import time
import tracemalloc
from pathlib import Path, PurePosixPath

import pytest
from PIL import Image, ImageStat
from pyembroidery import COLOR_CHANGE, JUMP, STITCH, EmbPattern, EmbThread

from hoopshelf.ingest.grouping import EmbroideryFile
from hoopshelf.previews import embroidery
from hoopshelf.previews.embroidery import (
    choose_preview_source,
    describe,
    load_pattern,
    preview_candidates,
    render_stitch_preview,
)
from tests.builders.embroidery import embroidery_bytes


def _file(name: str) -> EmbroideryFile:
    return EmbroideryFile(
        stored_path=PurePosixPath(name),
        format=name.rsplit(".", 1)[1].upper(),
        original_path=name,
    )


def _write(root: Path, name: str, content: bytes | None = None, **design) -> EmbroideryFile:
    fmt = name.rsplit(".", 1)[1]
    (root / name).write_bytes(content if content is not None else embroidery_bytes(fmt, **design))
    return _file(name)


def test_candidates_put_thread_color_formats_first_then_the_preferred_format():
    files = [_file("a.exp"), _file("a.dst"), _file("a.pes")]

    assert [f.format for f in preview_candidates(files, "EXP")] == ["PES", "EXP", "DST"]


def test_candidates_sort_the_remaining_formats_alphabetically():
    files = [_file("a.xxx"), _file("a.exp"), _file("a.dst"), _file("a.tbf")]

    assert [f.format for f in preview_candidates(files, "TBF")] == ["XXX", "TBF", "DST", "EXP"]


def test_a_readable_file_with_thread_colors_beats_the_preferred_format(tmp_path: Path):
    files = [_write(tmp_path, "a.exp"), _write(tmp_path, "a.jef")]

    source = choose_preview_source(files, tmp_path, "EXP")

    assert source is not None
    assert source[0].format == "JEF"


def test_a_damaged_file_with_thread_colors_falls_back_to_the_next_candidate(tmp_path: Path):
    files = [_write(tmp_path, "a.pes", b"random bytes" * 20), _write(tmp_path, "a.exp")]

    source = choose_preview_source(files, tmp_path, "PES")

    assert source is not None
    assert source[0].format == "EXP"


def test_a_colorless_format_is_used_when_nothing_carries_thread_colors(tmp_path: Path):
    files = [_write(tmp_path, "a.dst"), _write(tmp_path, "a.exp")]

    source = choose_preview_source(files, tmp_path, "EXP")

    assert source is not None
    assert source[0].format == "EXP"


def test_unreadable_formats_and_damaged_files_have_no_preview_source(tmp_path: Path):
    assert choose_preview_source([_write(tmp_path, "a.art", b"x" * 50)], tmp_path, "PES") is None
    assert choose_preview_source([_write(tmp_path, "a.pes", b"x" * 50)], tmp_path, "PES") is None


def test_a_file_without_stitches_is_not_loaded(tmp_path: Path):
    _write(tmp_path, "a.exp", b"")

    assert load_pattern(tmp_path / "a.exp") is None


def test_describe_reports_size_stitches_and_colors_of_a_pes_file(tmp_path: Path):
    _write(tmp_path, "a.pes", width_mm=40, height_mm=30, stitches=200, colors=2)
    pattern = load_pattern(tmp_path / "a.pes")

    assert pattern is not None
    info = describe(pattern)
    assert info.width_mm == 40.0
    assert info.height_mm == 30.0
    assert info.stitch_count == 200
    assert info.color_count == 2
    assert info.has_thread_colors is True


@pytest.mark.parametrize("fmt", ["exp", "dst"])
def test_colorless_formats_have_no_thread_colors_but_count_color_blocks(tmp_path: Path, fmt: str):
    _write(tmp_path, f"a.{fmt}", colors=2)
    pattern = load_pattern(tmp_path / f"a.{fmt}")

    assert pattern is not None
    info = describe(pattern)
    assert info.has_thread_colors is False
    assert info.color_count == 2


@pytest.mark.parametrize("fmt", ["u01", "tbf"])
def test_needle_changes_of_multi_needle_formats_count_as_colors(tmp_path: Path, fmt: str):
    _write(tmp_path, f"a.{fmt}", colors=3)
    pattern = load_pattern(tmp_path / f"a.{fmt}")

    assert pattern is not None
    assert pattern.count_color_changes() == 0
    assert describe(pattern).color_count == 3


def _needle_set_pattern() -> EmbPattern:
    pattern = EmbPattern()
    pattern.needle_change(needle=1)
    pattern.add_stitch_absolute(STITCH, 0, 0)
    pattern.add_stitch_absolute(STITCH, 100, 0)
    pattern.needle_change(needle=2)
    pattern.add_stitch_absolute(STITCH, 100, 100)
    pattern.add_stitch_absolute(STITCH, 0, 100)
    pattern.needle_change(needle=3)
    pattern.end()
    return pattern


def test_only_needle_changes_between_stitches_start_a_new_color():
    assert describe(_needle_set_pattern()).color_count == 2


def test_needle_changes_switch_the_drawing_color(tmp_path: Path):
    render_stitch_preview(_needle_set_pattern(), tmp_path / "preview.png", max_side_px=104)

    with Image.open(tmp_path / "preview.png") as image:
        top = image.getpixel((50, 6))
        bottom = image.getpixel((50, 97))
    assert top[3] == bottom[3] == 255
    assert top[:3] != bottom[:3]


def test_render_writes_a_transparent_png_within_the_size_limit(tmp_path: Path):
    _write(tmp_path, "a.pes", width_mm=40, height_mm=30)
    pattern = load_pattern(tmp_path / "a.pes")
    assert pattern is not None

    render_stitch_preview(pattern, tmp_path / "preview.png")

    with Image.open(tmp_path / "preview.png") as image:
        assert "A" in image.getbands()
        assert max(image.size) <= 1200
        assert image.getpixel((0, 0))[3] == 0
    assert [p.name for p in tmp_path.iterdir() if p.name.endswith(".tmp")] == []


def test_render_creates_missing_folders(tmp_path: Path):
    _write(tmp_path, "a.pes")
    pattern = load_pattern(tmp_path / "a.pes")
    assert pattern is not None

    render_stitch_preview(pattern, tmp_path / "previews" / "7" / "preview.png")

    assert (tmp_path / "previews" / "7" / "preview.png").exists()


def test_render_shrinks_large_designs_and_leaves_the_pattern_untouched(tmp_path: Path):
    _write(tmp_path, "a.pes", width_mm=400, height_mm=300)
    pattern = load_pattern(tmp_path / "a.pes")
    assert pattern is not None
    stitches_before = [list(stitch) for stitch in pattern.stitches]

    render_stitch_preview(pattern, tmp_path / "preview.png")

    with Image.open(io.BytesIO((tmp_path / "preview.png").read_bytes())) as image:
        assert 1100 <= max(image.size) <= 1200
    assert [list(stitch) for stitch in pattern.stitches] == stitches_before


def test_renders_of_a_colorless_design_are_identical(tmp_path: Path):
    _write(tmp_path, "a.exp", colors=3)
    pattern = load_pattern(tmp_path / "a.exp")
    assert pattern is not None

    render_stitch_preview(pattern, tmp_path / "one.png")
    render_stitch_preview(pattern, tmp_path / "two.png")

    assert (tmp_path / "one.png").read_bytes() == (tmp_path / "two.png").read_bytes()


def test_a_pattern_above_the_stitch_limit_is_not_loaded(tmp_path: Path, monkeypatch):
    _write(tmp_path, "a.pes", stitches=200)
    monkeypatch.setattr(embroidery, "MAX_STITCHES", 199)

    assert load_pattern(tmp_path / "a.pes") is None


def test_a_file_above_the_byte_limit_is_not_read(tmp_path: Path, monkeypatch):
    _write(tmp_path, "a.pes")
    size = (tmp_path / "a.pes").stat().st_size
    monkeypatch.setattr(embroidery, "MAX_EMBROIDERY_BYTES", size - 1)

    def read_must_not_run(*_args, **_kwargs):
        raise AssertionError("pyembroidery.read was called")

    monkeypatch.setattr(embroidery.pyembroidery, "read", read_must_not_run)

    assert load_pattern(tmp_path / "a.pes") is None


def test_a_file_at_the_byte_limit_is_read(tmp_path: Path, monkeypatch):
    _write(tmp_path, "a.pes")
    monkeypatch.setattr(embroidery, "MAX_EMBROIDERY_BYTES", (tmp_path / "a.pes").stat().st_size)

    assert load_pattern(tmp_path / "a.pes") is not None


def test_the_byte_limit_is_four_mebibytes():
    assert embroidery.MAX_EMBROIDERY_BYTES == 4 * 1024**2


def _gcode(tmp_path: Path, x: str) -> Path:
    path = tmp_path / "a.gcode"
    path.write_text(f"G0 X0 Y0\nG1 X1 Y1\nG1 X{x} Y2\nG1 X3 Y3\n")
    return path


@pytest.mark.parametrize("x", ["9" * 400, "9" * 300, "2500"], ids=["infinite", "1e300", "2.5m"])
def test_designs_with_absurd_coordinates_are_not_loaded(tmp_path: Path, x: str):
    assert load_pattern(_gcode(tmp_path, x)) is None


def test_a_design_just_inside_the_size_limit_is_loaded(tmp_path: Path):
    pattern = load_pattern(_gcode(tmp_path, "1990"))

    assert pattern is not None
    assert describe(pattern).width_mm == 1990.0


def test_jumps_break_the_drawn_lines(tmp_path: Path):
    pattern = EmbPattern()
    pattern.add_stitch_absolute(STITCH, 0, 0)
    pattern.add_stitch_absolute(STITCH, 1000, 0)
    pattern.add_stitch_absolute(JUMP, 1000, 500)
    pattern.add_stitch_absolute(STITCH, 1000, 1000)
    pattern.add_stitch_absolute(STITCH, 0, 1000)

    render_stitch_preview(pattern, tmp_path / "preview.png", max_side_px=102)

    with Image.open(tmp_path / "preview.png") as image:
        assert image.getpixel((51, 6))[3] == 255
        assert image.getpixel((51, 95))[3] == 255
        assert image.getpixel((95, 51))[3] == 0


def _filled_square(angle: float, color: int = 0xE07020) -> EmbPattern:
    """Rows of 3.5 mm stitches, one thread width apart, turned by the angle."""
    pattern = EmbPattern()
    pattern.add_thread(EmbThread(color))
    for row in range(-40, 41):
        columns = range(-5, 6) if row % 2 else range(5, -6, -1)
        for column in columns:
            x, y = column * 35, row * 4
            pattern.add_stitch_absolute(
                STITCH,
                x * math.cos(angle) - y * math.sin(angle),
                x * math.sin(angle) + y * math.cos(angle),
            )
    return pattern


def _center_of(pattern: EmbPattern, target: Path) -> Image.Image:
    render_stitch_preview(pattern, target)
    with Image.open(target) as image:
        x, y = image.width // 2, image.height // 2
        return image.crop((x - 40, y - 40, x + 40, y + 40))


def test_rows_of_stitches_close_to_an_area_without_gaps(tmp_path: Path):
    center = _center_of(_filled_square(0.3), tmp_path / "preview.png")

    assert center.getchannel("A").getextrema() == (255, 255)


@pytest.mark.parametrize("angle", [0, math.pi / 4, math.pi / 2, 3 * math.pi / 4])
def test_a_filled_area_keeps_the_color_of_its_thread(tmp_path: Path, angle: float):
    center = _center_of(_filled_square(angle, 0xE07020), tmp_path / "preview.png")

    average = center.convert("RGB").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))

    assert average == pytest.approx((0xE0, 0x70, 0x20), abs=20)


def test_areas_stitched_in_different_directions_differ_in_brightness(tmp_path: Path):
    along, across = (
        ImageStat.Stat(_center_of(_filled_square(angle), tmp_path / "preview.png").convert("L"))
        for angle in (math.pi / 4, 3 * math.pi / 4)
    )

    assert across.mean[0] - along.mean[0] > 5


def test_a_single_line_stays_visible_in_a_very_large_design(tmp_path: Path):
    pattern = EmbPattern()
    pattern.add_stitch_absolute(STITCH, 0, 0)
    pattern.add_stitch_absolute(STITCH, 10_000, 0)
    pattern.add_stitch_absolute(STITCH, 10_000, 10_000)

    render_stitch_preview(pattern, tmp_path / "preview.png")

    with Image.open(tmp_path / "preview.png") as image:
        column = [image.getpixel((600, y))[3] for y in range(14)]
    assert sum(column) >= 2 * 255


def test_a_file_made_of_color_changes_is_drawn_in_little_memory(tmp_path: Path):
    pattern = EmbPattern()
    pattern.add_stitch_absolute(STITCH, 0, 0)
    pattern.stitches.extend([[0, 0, COLOR_CHANGE]] * 200_000)
    pattern.add_stitch_absolute(STITCH, 100, 0)

    tracemalloc.start()
    try:
        render_stitch_preview(pattern, tmp_path / "preview.png")
        peak_bytes = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    assert peak_bytes < 10 * 1024**2


@pytest.mark.slow
def test_render_time_for_20000_full_canvas_diagonal_stitches(tmp_path: Path):
    pattern = EmbPattern()
    for index in range(20_000):
        corner = 4000 if index % 2 else 0
        pattern.add_stitch_absolute(STITCH, corner, 4000 - corner)

    started = time.perf_counter()
    render_stitch_preview(pattern, tmp_path / "hostile.png")
    seconds = time.perf_counter() - started

    print(f"render of 20000 full-canvas diagonal stitches took {seconds:.2f} s")
    assert seconds <= 5


@pytest.mark.slow
def test_render_time_for_20000_benign_stitches(tmp_path: Path):
    _write(tmp_path, "big.pes", width_mm=150, height_mm=150, stitches=20_000, colors=6)
    pattern = load_pattern(tmp_path / "big.pes")
    assert pattern is not None

    started = time.perf_counter()
    render_stitch_preview(pattern, tmp_path / "big.png")
    seconds = time.perf_counter() - started

    print(f"render of 20000 benign stitches took {seconds:.2f} s")
    assert seconds <= 5
