import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import pyembroidery
from PIL import Image, ImageDraw
from pyembroidery import (
    COLOR_CHANGE,
    COMMAND_MASK,
    NEEDLE_SET,
    STITCH,
    EmbPattern,
    EmbThread,
)

from hoopshelf.ingest.classify import READABLE_EMBROIDERY_EXTENSIONS
from hoopshelf.ingest.grouping import EmbroideryFile
from hoopshelf.previews.atomic import atomic_target

COLOR_FIRST_FORMATS = ("PES", "VP3", "JEF", "HUS", "XXX", "PEC", "SEW", "SHV", "PCS")
FALLBACK_THREAD_COLORS = (
    0x0F6B5C,
    0xE3825A,
    0x2457A6,
    0x8A5A00,
    0xB42318,
    0x2E7D4F,
    0x221E1A,
    0x635A51,
)

_UNITS_PER_MM = 10
_PNG_MARGIN_PX = 2
_LINE_WIDTH_PX = 3
MAX_STITCHES = 1_000_000
MAX_EMBROIDERY_BYTES = 4 * 1024**2
MAX_DESIGN_MM = 2000


@dataclass(frozen=True)
class DesignInfo:
    width_mm: float
    height_mm: float
    stitch_count: int
    color_count: int
    has_thread_colors: bool


def preview_candidates(
    files: Sequence[EmbroideryFile], preferred_format: str
) -> list[EmbroideryFile]:
    return sorted(files, key=lambda file: _candidate_rank(file, preferred_format))


def _candidate_rank(file: EmbroideryFile, preferred_format: str) -> tuple[int, int | str, str]:
    if file.format in COLOR_FIRST_FORMATS:
        return (0, COLOR_FIRST_FORMATS.index(file.format), str(file.stored_path))
    if file.format == preferred_format:
        return (1, "", str(file.stored_path))
    return (2, file.format, str(file.stored_path))


def load_pattern(path: Path) -> EmbPattern | None:
    """Read a file, or return None if it is unreadable, implausible or has no stitches.

    Files above MAX_EMBROIDERY_BYTES are not read at all: pyembroidery holds every stitch in
    memory before any stitch limit could apply.
    Formats without real thread colors lose the threads pyembroidery makes up for them.
    """
    extension = path.suffix.removeprefix(".").lower()
    if extension not in READABLE_EMBROIDERY_EXTENSIONS:
        return None
    try:
        if path.stat().st_size > MAX_EMBROIDERY_BYTES:
            return None
        pattern = pyembroidery.read(str(path))
    except Exception:  # noqa: BLE001  (readers raise anything on damaged input)
        return None
    if pattern is None or not 0 < len(pattern.stitches) <= MAX_STITCHES:
        return None
    if _stitch_count(pattern) == 0 or not _has_plausible_bounds(pattern):
        return None
    if extension.upper() not in COLOR_FIRST_FORMATS:
        pattern.threadlist = []
    return pattern


def _has_plausible_bounds(pattern: EmbPattern) -> bool:
    min_x, min_y, max_x, max_y = pattern.bounds()
    if not all(math.isfinite(bound) for bound in (min_x, min_y, max_x, max_y)):
        return False
    return max(max_x - min_x, max_y - min_y) <= MAX_DESIGN_MM * _UNITS_PER_MM


def describe(pattern: EmbPattern) -> DesignInfo:
    min_x, min_y, max_x, max_y = pattern.bounds()
    return DesignInfo(
        width_mm=round((max_x - min_x) / _UNITS_PER_MM, 1),
        height_mm=round((max_y - min_y) / _UNITS_PER_MM, 1),
        stitch_count=_stitch_count(pattern),
        color_count=_thread_count(pattern),
        has_thread_colors=bool(pattern.threadlist),
    )


def choose_preview_source(
    files: Sequence[EmbroideryFile], files_root: Path, preferred_format: str
) -> tuple[EmbroideryFile, EmbPattern] | None:
    first_readable: tuple[EmbroideryFile, EmbPattern] | None = None
    for candidate in preview_candidates(files, preferred_format):
        pattern = load_pattern(files_root / candidate.stored_path)
        if pattern is None:
            continue
        if pattern.threadlist:
            return candidate, pattern
        if first_readable is None:
            first_readable = (candidate, pattern)
    return first_readable


def render_stitch_preview(pattern: EmbPattern, target_png: Path, max_side_px: int = 1200) -> None:
    """Draw the pattern into a transparent PNG; missing parent folders are created."""
    min_x, min_y, max_x, max_y = pattern.bounds()
    longest_side = max(max_x - min_x, max_y - min_y, 1)
    scale = min(1.0, (max_side_px - 2 * _PNG_MARGIN_PX) / longest_side)
    canvas = Image.new(
        "RGBA",
        (
            round((max_x - min_x) * scale) + 2 * _PNG_MARGIN_PX,
            round((max_y - min_y) * scale) + 2 * _PNG_MARGIN_PX,
        ),
    )
    drawing = ImageDraw.Draw(canvas)
    threads = _drawing_threads(pattern)
    for points, thread_index in _stitch_runs(pattern):
        thread = threads[thread_index]
        color = (thread.get_red(), thread.get_green(), thread.get_blue(), 255)
        scaled_points = [
            ((x - min_x) * scale + _PNG_MARGIN_PX, (y - min_y) * scale + _PNG_MARGIN_PX)
            for x, y in points
        ]
        drawing.line(scaled_points, fill=color, width=_LINE_WIDTH_PX)
    with atomic_target(target_png) as temporary_png:
        canvas.save(temporary_png, "PNG")


def _stitch_runs(pattern: EmbPattern) -> Iterator[tuple[list[tuple[float, float]], int]]:
    """Yield connected stitch runs with their thread index; any other command ends a run."""
    points: list[tuple[float, float]] = []
    run_thread_index = 0
    for x, y, command, thread_index in _commands_with_thread_index(pattern):
        if command == STITCH:
            points.append((x, y))
            run_thread_index = thread_index
            continue
        if points:
            yield _drawable(points), run_thread_index
            points = []
    if points:
        yield _drawable(points), run_thread_index


def _commands_with_thread_index(
    pattern: EmbPattern,
) -> Iterator[tuple[float, float, int, int]]:
    """Yield every command with the index of the thread sewn at that point.

    A color change moves to the next thread. A needle set does so only between stitches,
    because multi-needle readers also emit one before the first stitch.
    """
    thread_index = 0
    sewn_with_thread = False
    needle_set_since_sewing = False
    for x, y, command in pattern.stitches:
        command &= COMMAND_MASK
        if command == STITCH:
            if needle_set_since_sewing and sewn_with_thread:
                thread_index += 1
            sewn_with_thread = True
            needle_set_since_sewing = False
        elif command == COLOR_CHANGE:
            thread_index += 1
            sewn_with_thread = False
            needle_set_since_sewing = False
        elif command == NEEDLE_SET:
            needle_set_since_sewing = True
        yield x, y, command, thread_index


def _thread_count(pattern: EmbPattern) -> int:
    last_thread_index = 0
    for *_, thread_index in _commands_with_thread_index(pattern):
        last_thread_index = thread_index
    return last_thread_index + 1


def _drawable(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return points if len(points) > 1 else points * 2


def _drawing_threads(pattern: EmbPattern) -> list[EmbThread]:
    return [
        pattern.threadlist[index]
        if index < len(pattern.threadlist)
        else EmbThread(FALLBACK_THREAD_COLORS[index % len(FALLBACK_THREAD_COLORS)])
        for index in range(_thread_count(pattern))
    ]


def _stitch_count(pattern: EmbPattern) -> int:
    return pattern.count_stitch_commands(STITCH)
