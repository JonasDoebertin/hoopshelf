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


def write_derivatives(source: Path | Image.Image, thumb: Path, full: Path) -> bool:
    """Write WebP thumbnail and full-size derivatives; False if the source is unusable.

    Nothing is written when the result is False. If writing fails, the files already at
    the output paths stay as they were.
    """
    image = source if isinstance(source, Image.Image) else _read(source)
    if image is None:
        return False
    _write_both(((_shrunk(image, THUMB_MAX_PX), thumb), (_shrunk(image, FULL_MAX_PX), full)))
    return True


def _read(source: Path) -> Image.Image | None:
    try:
        with Image.open(source, formats=SOURCE_FORMATS) as opened:
            if opened.width * opened.height > MAX_SOURCE_PIXELS:
                return None
            upright = ImageOps.exif_transpose(opened)
            upright.load()
        return upright.convert("RGBA" if _has_alpha(upright) else "RGB")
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
