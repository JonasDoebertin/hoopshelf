"""Draws the first page of one PDF; runs as a process of its own, see `pdf_page`."""

import resource
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

PAGE_WIDTH_PX = 684
"""Three times the 228 px the app shows a page at, for the sharpest screens."""
MAX_HEIGHT_TO_WIDTH = 2
"""The app shows the top of a page, so the rest of an extremely long one is cut off."""
MAX_MEMORY_BYTES = 1024**3
_WEBP_QUALITY = 82


def main(source: Path, target: Path, max_seconds: int) -> None:
    _limit_resources(max_seconds)
    _draw(source).save(target, "WEBP", quality=_WEBP_QUALITY)


def _limit_resources(max_seconds: int) -> None:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (max_seconds, max_seconds))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))


def _draw(source: Path) -> Image.Image:
    with pdfium.PdfDocument(source) as document:
        page = document[0]
        width, height = page.get_size()
        cut_off = max(0, height - width * MAX_HEIGHT_TO_WIDTH)
        bitmap = page.render(
            scale=PAGE_WIDTH_PX / width, crop=(0, cut_off, 0, 0), limit_image_cache=True
        )
        return bitmap.to_pil().convert("RGB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
