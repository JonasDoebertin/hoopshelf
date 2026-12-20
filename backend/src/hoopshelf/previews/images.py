import warnings
from contextlib import ExitStack
from pathlib import Path

from PIL import Image, ImageOps

from hoopshelf.previews.atomic import atomic_target

THUMB_MAX_PX = 480
FULL_MAX_PX = 1600
MAX_SOURCE_PIXELS = 60_000_000
_WEBP_QUALITY = 82

Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS


def write_derivatives(source: Path, thumb: Path, full: Path) -> bool:
    """Write WebP thumbnail and full-size derivatives; False if the source is unusable.

    Nothing exists at the output paths when the result is False.
    """
    resized = _read_resized(source, (THUMB_MAX_PX, FULL_MAX_PX))
    if resized is None:
        return False
    thumb_image, full_image = resized
    _write_both(((thumb_image, thumb), (full_image, full)))
    return True


def _read_resized(source: Path, max_sides: tuple[int, ...]) -> list[Image.Image] | None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        try:
            with Image.open(source) as opened:
                upright = ImageOps.exif_transpose(opened)
                upright.load()
            upright = upright.convert("RGBA" if _has_alpha(upright) else "RGB")
            return [_shrunk(upright, max_side) for max_side in max_sides]
        except Exception:  # noqa: BLE001  (decoders raise anything on damaged input)
            return None


def _has_alpha(image: Image.Image) -> bool:
    return "A" in image.getbands() or "transparency" in image.info


def _shrunk(image: Image.Image, max_side: int) -> Image.Image:
    copy = image.copy()
    copy.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return copy


def _write_both(outputs: tuple[tuple[Image.Image, Path], ...]) -> None:
    try:
        with ExitStack() as stack:
            for image, target in outputs:
                temporary = stack.enter_context(atomic_target(target))
                image.save(temporary, "WEBP", quality=_WEBP_QUALITY)
    except BaseException:
        for _, target in outputs:
            target.unlink(missing_ok=True)
        raise
