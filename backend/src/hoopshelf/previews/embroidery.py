import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise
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

STITCH_DRAWING_VERSION = 2
"""Raise it when the drawing changes, and every library redraws its previews after the update."""

_UNITS_PER_MM = 10
_MAX_PX_PER_UNIT = 2.0
_ENLARGED_SIDE_PX = 900
"""How large a small design is drawn at most; more pixels only make the upload slower."""
_THREAD_WIDTH_UNITS = 4.6
_MIN_THREAD_WIDTH_PX = 3.0
_MARGIN_PX = 6
_OVERSAMPLING = 2
_LIGHT_FROM_TOP_LEFT = math.pi / 4
_LIGHT_LEVELS = 8
_THREAD_EDGE_BRIGHTNESS = (0.88, 0.94)
_THREAD_CORE_BRIGHTNESS = (1.0, 1.12)
_THREAD_CORE_WIDTH = 0.55
MAX_STITCHES = 1_000_000
MAX_EMBROIDERY_BYTES = 4 * 1024**2
MAX_DESIGN_MM = 2000


type Point = tuple[float, float]
type ThreadColor = tuple[int, int, int]
type Color = tuple[int, int, int, int]


@dataclass(frozen=True)
class ThreadShade:
    edge: Color
    core: Color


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
    with atomic_target(target_png) as temporary_png:
        draw_stitch_preview(pattern, max_side_px).save(temporary_png, "PNG")


def draw_stitch_preview(pattern: EmbPattern, max_side_px: int = 1200) -> Image.Image:
    """Draw the pattern on a transparent background.

    Every stitch is a thread of its real width with a dark edge and a light core, brighter the
    more it lies across the light, so the direction of the stitches shows in filled areas.
    """
    min_x, min_y, max_x, max_y = pattern.bounds()
    longest_side = max(max_x - min_x, max_y - min_y, 1)
    enlarged = max(1.0, _ENLARGED_SIDE_PX / longest_side)
    scale = min(_MAX_PX_PER_UNIT, enlarged, (max_side_px - 2 * _MARGIN_PX) / longest_side)
    width = round((max_x - min_x) * scale) + 2 * _MARGIN_PX
    height = round((max_y - min_y) * scale) + 2 * _MARGIN_PX
    canvas = Image.new("RGBA", (width * _OVERSAMPLING, height * _OVERSAMPLING))
    drawing = ImageDraw.Draw(canvas)
    thread_width = max(_MIN_THREAD_WIDTH_PX, _THREAD_WIDTH_UNITS * scale) * _OVERSAMPLING
    for points, thread_index in _stitch_runs(pattern):
        shades = _thread_shades(_thread_color(pattern, thread_index))
        scaled_points = [
            (
                ((x - min_x) * scale + _MARGIN_PX) * _OVERSAMPLING,
                ((y - min_y) * scale + _MARGIN_PX) * _OVERSAMPLING,
            )
            for x, y in points
        ]
        for start, end in pairwise(scaled_points):
            _draw_stitch(drawing, start, end, thread_width, shades)
    return canvas.reduce(_OVERSAMPLING)


def _draw_stitch(
    drawing: ImageDraw.ImageDraw,
    start: Point,
    end: Point,
    width: float,
    shades: Sequence[ThreadShade],
) -> None:
    dx, dy = end[0] - start[0], end[1] - start[1]
    light = abs(math.sin(math.atan2(dy, dx) - _LIGHT_FROM_TOP_LEFT))
    shade = shades[min(_LIGHT_LEVELS - 1, int(light * _LIGHT_LEVELS))]
    drawing.line((start, end), fill=shade.edge, width=round(width))
    inset = min(0.12, 0.2 * width / max(math.hypot(dx, dy), 1))
    core_start = (start[0] + dx * inset, start[1] + dy * inset)
    core_end = (end[0] - dx * inset, end[1] - dy * inset)
    drawing.line((core_start, core_end), fill=shade.core, width=round(width * _THREAD_CORE_WIDTH))


@lru_cache(maxsize=256)
def _thread_shades(color: ThreadColor) -> list[ThreadShade]:
    """The shades of a thread from lying along the light to lying across it.

    Made per color and only when drawn: a hostile file can change the color a million times.
    """
    lights = [level / (_LIGHT_LEVELS - 1) for level in range(_LIGHT_LEVELS)]
    return [
        ThreadShade(
            edge=_with_brightness(color, _between(_THREAD_EDGE_BRIGHTNESS, light)),
            core=_with_brightness(color, _between(_THREAD_CORE_BRIGHTNESS, light)),
        )
        for light in lights
    ]


def _between(limits: tuple[float, float], share: float) -> float:
    return limits[0] + (limits[1] - limits[0]) * share


def _with_brightness(color: ThreadColor, brightness: float) -> Color:
    """Darken the color below a brightness of 1, and mix it with white above."""
    if brightness <= 1:
        red, green, blue = (round(channel * brightness) for channel in color)
    else:
        red, green, blue = (
            round(channel + (255 - channel) * (brightness - 1)) for channel in color
        )
    return red, green, blue, 255


def _stitch_runs(pattern: EmbPattern) -> Iterator[tuple[list[Point], int]]:
    """Yield connected stitch runs with their thread index; any other command ends a run."""
    points: list[Point] = []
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


def _drawable(points: list[Point]) -> list[Point]:
    return points if len(points) > 1 else points * 2


def _thread_color(pattern: EmbPattern, thread_index: int) -> ThreadColor:
    if thread_index < len(pattern.threadlist):
        thread = pattern.threadlist[thread_index]
    else:
        fallback = FALLBACK_THREAD_COLORS[thread_index % len(FALLBACK_THREAD_COLORS)]
        thread = EmbThread(fallback)
    return thread.get_red(), thread.get_green(), thread.get_blue()


def _stitch_count(pattern: EmbPattern) -> int:
    return pattern.count_stitch_commands(STITCH)
