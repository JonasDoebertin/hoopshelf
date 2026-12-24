"""Pictures of the first page of PDF instructions.

PDFs are untrusted and PDFium is native code that no thread can interrupt, so every page is
drawn in a process of its own: a file that crashes, hangs or eats memory costs its preview,
never the app.
"""

import logging
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

from PIL import Image

PAGE_DRAWING_VERSION = 1
MAX_PDF_BYTES = 50 * 1024**2
MAX_SECONDS = 20
_RENDERER_MODULE = "hoopshelf.previews.pdf_renderer"

logger = logging.getLogger(__name__)


class PageSize(NamedTuple):
    width_px: int
    height_px: int


def draw_first_page(source: Path, target: Path) -> PageSize | None:
    """Write the first page of a PDF as WebP; None, and no file, if it cannot be drawn."""
    try:
        if source.stat().st_size > MAX_PDF_BYTES:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        _render_in_own_process(source, target)
        with Image.open(target, formats=("WEBP",)) as page:
            return PageSize(*page.size)
    except (OSError, subprocess.SubprocessError) as error:
        logger.info("No page preview for %s: %s", source.name, _reason(error))
        target.unlink(missing_ok=True)
        return None


def _render_in_own_process(source: Path, target: Path) -> None:
    """The process gets no environment, so it never sees the secrets of the app."""
    subprocess.run(
        [sys.executable, "-I", "-m", _RENDERER_MODULE, source, target, str(MAX_SECONDS)],
        env={},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=MAX_SECONDS,
        check=True,
    )


def _reason(error: Exception) -> str:
    if isinstance(error, subprocess.CalledProcessError) and error.stderr:
        return error.stderr.decode(errors="replace").strip().splitlines()[-1]
    return str(error)
