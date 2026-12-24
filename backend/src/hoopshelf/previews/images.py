from contextlib import ExitStack
from pathlib import Path

from PIL import Image, ImageOps

from hoopshelf.previews.atomic import atomic_target

THUMB_MAX_PX = 480
FULL_MAX_PX = 1600
MAX_SOURCE_PIXELS = 60_000_000
SOURCE_FORMATS = ("BMP", "GIF", "JPEG", "PNG", "WEBP")
_WEBP_QUALITY = 82
_WEBP_EFFORT = 2
"""Half the time of the default effort of 4, for files a few percent larger."""


def write_derivatives(source: Path, thumb: Path, full: Path) -> bool:
    """Write WebP thumbnail and full-size derivatives; False if the source is unusable.

    Nothing is written when the result is False. If writing fails, the files already at
    the output paths stay as they were.
    """
    resized = _read_resized(source, (THUMB_MAX_PX, FULL_MAX_PX))
    if resized is None:
        return False
    thumb_image, full_image = resized
    _write_both(((thumb_image, thumb), (full_image, full)))
    return True


def _read_resized(source: Path, max_sides: tuple[int, ...]) -> list[Image.Image] | None:
    try:
        with Image.open(source, formats=SOURCE_FORMATS) as opened:
            if opened.width * opened.height > MAX_SOURCE_PIXELS:
                return None
            upright = ImageOps.exif_transpose(opened)
            upright.load()
        upright = upright.convert("RGBA" if _has_alpha(upright) else "RGB")
        return [_shrunk(upright, max_side) for max_side in max_sides]
    except Exception:  # noqa: BLE001  (decoders raise anything; huge sizes raise DecompressionBombError)
        return None


def _has_alpha(image: Image.Image) -> bool:
    return "A" in image.getbands() or "transparency" in image.info


def _shrunk(image: Image.Image, max_side: int) -> Image.Image:
    copy = image.copy()
    copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return copy


def _write_both(outputs: tuple[tuple[Image.Image, Path], ...]) -> None:
    """Replace the targets only after every output has been written in full."""
    with ExitStack() as stack:
        for image, target in outputs:
            temporary = stack.enter_context(atomic_target(target))
            image.save(temporary, "WEBP", quality=_WEBP_QUALITY, method=_WEBP_EFFORT)
