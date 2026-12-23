import hashlib
import tempfile
from dataclasses import dataclass
from pathlib import Path

from pyembroidery import COLOR_CHANGE, STITCH, EmbPattern, EmbThread, read, write

# pyembroidery can read HUS but has no HUS writer; JEF is the closest writable format.
WRITE_SUBSTITUTES = {"hus": "jef"}

_PALETTE = [0xC0392B, 0x2980B9, 0x27AE60, 0xF1C40F, 0x8E44AD, 0xE67E22, 0x16A085, 0x34495E]
_UNITS_PER_MM = 10
_DEFAULT_ZIGZAG_CYCLES = 4
_FIXED_WRITE_SETTINGS = {"date": "20260101000000"}


def embroidery_bytes(
    fmt: str,
    *,
    width_mm: float = 40.0,
    height_mm: float = 30.0,
    stitches: int = 200,
    colors: int = 2,
    seed: str | None = None,
) -> bytes:
    """Serialize a zig-zag pattern with the given stitch and color count.

    The seed picks the zig-zag rhythm, so patterns with different seeds differ in every format
    while all formats of one seed describe the same shape.

    Formats without a pyembroidery writer are written in their substitute format.
    Writers that stamp the current date (JEF) get a fixed one, so equal inputs give equal bytes.
    """
    written_format = WRITE_SUBSTITUTES.get(fmt, fmt)
    pattern = _pattern(width_mm, height_mm, stitches, colors, _Rhythm.from_seed(seed))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / f"pattern.{written_format}"
        write(pattern, str(path), dict(_FIXED_WRITE_SETTINGS))
        return path.read_bytes()


def read_pattern(path: Path) -> EmbPattern:
    return read(str(path))


@dataclass(frozen=True)
class _Rhythm:
    cycles: int
    phase: float

    @classmethod
    def from_seed(cls, seed: str | None) -> _Rhythm:
        if seed is None:
            return cls(_DEFAULT_ZIGZAG_CYCLES, 0.0)
        digest = hashlib.sha256(seed.encode()).digest()
        return cls(cycles=3 + digest[0] % 6, phase=int.from_bytes(digest[1:5]) / 2**32)


def _pattern(
    width_mm: float, height_mm: float, stitches: int, colors: int, rhythm: _Rhythm
) -> EmbPattern:
    pattern = EmbPattern()
    for index in range(colors):
        pattern.add_thread(EmbThread(_PALETTE[index % len(_PALETTE)]))
    width = width_mm * _UNITS_PER_MM
    height = height_mm * _UNITS_PER_MM
    per_color = [stitches // colors + (1 if i < stitches % colors else 0) for i in range(colors)]
    progresses = [index / max(stitches - 1, 1) for index in range(stitches)]
    waves = [_triangle(progress, rhythm) for progress in progresses]
    low, high = min(waves), max(waves)
    heights = [(wave - low) / (high - low) if high > low else 0.0 for wave in waves]
    drawn = 0
    for color_index, count in enumerate(per_color):
        if color_index:
            pattern.add_command(COLOR_CHANGE)
        for _ in range(count):
            pattern.add_stitch_absolute(
                STITCH, round(width * progresses[drawn]), round(height * heights[drawn])
            )
            drawn += 1
    pattern.end()
    return pattern


def _triangle(progress: float, rhythm: _Rhythm) -> float:
    phase = (progress * rhythm.cycles + rhythm.phase) % 1.0
    return 2 * phase if phase < 0.5 else 2 * (1 - phase)


def stitch_count(pattern: EmbPattern) -> int:
    return sum(1 for _, _, command in pattern.stitches if command & 0xFF == STITCH)
