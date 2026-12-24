import subprocess
import sys

import pytest
from PIL import Image

from hoopshelf.previews import pdf_page
from hoopshelf.previews.pdf_page import draw_first_page
from tests.builders.documents import pdf_bytes, pdf_pages_bytes


@pytest.fixture
def draw(tmp_path):
    def draw(data: bytes):
        source, target = tmp_path / "Anleitung.pdf", tmp_path / "previews" / "page.webp"
        source.write_bytes(data)
        size = draw_first_page(source, target)
        if size is None:
            assert not target.exists()
            return None
        with Image.open(target) as page:
            assert page.format == "WEBP"
            assert page.size == size
            return page.convert("L")

    return draw


def ink(page: Image.Image) -> int:
    return sum(page.histogram()[:128])


def with_media_box(data: bytes, media_box: str) -> bytes:
    return data.replace(b"/MediaBox [0 0 595 842]", f"/MediaBox [{media_box}]".encode())


def test_the_page_is_as_wide_as_the_app_needs_it(draw):
    page = draw(pdf_bytes([("Herbstblätter", 24)]))

    assert page.size == (684, 968)
    assert ink(page) > 0


def test_only_the_first_page_is_drawn(draw):
    page = draw(pdf_pages_bytes([[], [("Second page", 60)]]))

    assert ink(page) == 0


def test_a_landscape_page_keeps_its_shape(draw):
    assert draw(with_media_box(pdf_bytes([]), "0 0 842 595")).size == (684, 484)


def test_an_extremely_long_page_shows_its_top(draw):
    data = with_media_box(pdf_bytes([("Top line", 40)]), "0 -9000 595 842")

    page = draw(data)

    assert page.size == (684, 1368)
    assert ink(page.crop((0, 0, 684, 200))) > 0


@pytest.mark.parametrize(
    "data",
    [b"", b"not a PDF", b"%PDF-1.4\n%%EOF\n", pdf_pages_bytes([])],
    ids=["empty", "other content", "no objects", "no pages"],
)
def test_a_file_without_a_page_has_no_preview(draw, data):
    assert draw(data) is None


def test_a_missing_file_has_no_preview(tmp_path):
    assert draw_first_page(tmp_path / "gone.pdf", tmp_path / "page.webp") is None


def test_an_oversized_file_is_not_opened(draw, monkeypatch):
    monkeypatch.setattr(pdf_page, "MAX_PDF_BYTES", 100)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: pytest.fail("opened"))

    assert draw(pdf_bytes([("Text", 12)])) is None


@pytest.mark.parametrize(
    "script",
    ["import os; os.abort()", "import time; time.sleep(60)"],
    ids=["crashes", "hangs"],
)
def test_a_file_that_breaks_the_renderer_only_costs_its_preview(draw, monkeypatch, script):
    run = subprocess.run
    monkeypatch.setattr(
        subprocess, "run", lambda command, **options: run([sys.executable, "-c", script], **options)
    )
    monkeypatch.setattr(pdf_page, "MAX_SECONDS", 1)

    assert draw(pdf_bytes([("Text", 12)])) is None


def test_the_renderer_does_not_see_the_environment_of_the_app(draw, monkeypatch):
    run, environments = subprocess.run, []

    def recording(command, **options):
        environments.append(options["env"])
        return run(command, **options)

    monkeypatch.setenv("HOOPSHELF_PASSWORD", "secret")
    monkeypatch.setattr(subprocess, "run", recording)

    assert draw(pdf_bytes([("Text", 12)])) is not None
    assert environments == [{}]
