import tempfile
from pathlib import Path

from pyembroidery import COLOR_CHANGE, STITCH, EmbPattern, EmbThread, read, write

# pyembroidery can read HUS but has no HUS writer; JEF is the closest writable format.
WRITE_SUBSTITUTES = {"hus": "jef"}

_PALETTE = [0xC0392B, 0x2980B9, 0x27AE60, 0xF1C40F, 0x8E44AD, 0xE67E22, 0x16A085, 0x34495E]
_UNITS_PER_MM = 10
_ZIGZAG_CYCLES = 4


def embroidery_bytes(
    fmt: str,
    *,
    width_mm: float = 40.0,
    height_mm: float = 30.0,
    stitches: int = 200,
    colors: int = 2,
) -> bytes:
    """Serialize a zig-zag pattern with the given stitch and color count.

    Formats without a pyembroidery writer are written in their substitute format.
    """
    written_format = WRITE_SUBSTITUTES.get(fmt, fmt)
    pattern = _pattern(width_mm, height_mm, stitches, colors)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / f"pattern.{written_format}"
        write(pattern, str(path))
        return path.read_bytes()


def read_pattern(path: Path) -> EmbPattern:
    return read(str(path))


def _pattern(width_mm: float, height_mm: float, stitches: int, colors: int) -> EmbPattern:
    pattern = EmbPattern()
    for index in range(colors):
        pattern.add_thread(EmbThread(_PALETTE[index % len(_PALETTE)]))
    width = width_mm * _UNITS_PER_MM
    height = height_mm * _UNITS_PER_MM
    per_color = [stitches // colors + (1 if i < stitches % colors else 0) for i in range(colors)]
    drawn = 0
    for color_index, count in enumerate(per_color):
        if color_index:
            pattern.add_command(COLOR_CHANGE)
        for _ in range(count):
            progress = drawn / max(stitches - 1, 1)
            pattern.add_stitch_absolute(STITCH, width * progress, height * _triangle(progress))
            drawn += 1
    pattern.end()
    return pattern


def _triangle(progress: float) -> float:
    phase = (progress * _ZIGZAG_CYCLES) % 1.0
    return 2 * phase if phase < 0.5 else 2 * (1 - phase)


def stitch_count(pattern: EmbPattern) -> int:
    return sum(1 for _, _, command in pattern.stitches if command & 0xFF == STITCH)
