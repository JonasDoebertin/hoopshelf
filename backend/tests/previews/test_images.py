import io
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from PIL import Image

from hoopshelf.ingest.classify import IMAGE_EXTENSIONS
from hoopshelf.previews.images import (
    FULL_MAX_PX,
    SOURCE_FORMATS,
    THUMB_MAX_PX,
    write_derivatives,
)
from tests.builders.images import (
    animated_gif_bytes,
    jpeg_bytes,
    png_header_claiming,
    solid_image_bytes,
)


def _derive(tmp_path: Path, content: bytes) -> tuple[bool, Path, Path]:
    source = tmp_path / "source.bin"
    source.write_bytes(content)
    thumb = tmp_path / "out" / "thumb.webp"
    full = tmp_path / "out" / "full.webp"
    thumb.parent.mkdir(exist_ok=True)
    return write_derivatives(source, thumb, full), thumb, full


def test_large_photos_shrink_to_the_thumb_and_full_limits(tmp_path: Path):
    written, thumb, full = _derive(tmp_path, solid_image_bytes(3000, 2000))

    assert written is True
    with Image.open(thumb) as thumb_image, Image.open(full) as full_image:
        assert thumb_image.format == full_image.format == "WEBP"
        assert thumb_image.size == (THUMB_MAX_PX, 320)
        assert full_image.size == (FULL_MAX_PX, 1067)


def test_small_images_are_not_enlarged(tmp_path: Path):
    _, thumb, full = _derive(tmp_path, solid_image_bytes(300, 200))

    with Image.open(thumb) as thumb_image, Image.open(full) as full_image:
        assert thumb_image.size == full_image.size == (300, 200)


def test_exif_orientation_is_applied(tmp_path: Path):
    _, thumb, full = _derive(tmp_path, jpeg_bytes(300, 200, orientation=6))

    for output in (thumb, full):
        with Image.open(output) as image:
            assert image.size == (200, 300)


def test_unreadable_bytes_give_false_and_no_files(tmp_path: Path):
    written, thumb, full = _derive(tmp_path, b"definitely not an image" * 10)

    assert written is False
    assert not thumb.exists()
    assert not full.exists()
    assert list(thumb.parent.iterdir()) == []


def test_a_missing_source_gives_false(tmp_path: Path):
    assert (
        write_derivatives(tmp_path / "missing.jpg", tmp_path / "t.webp", tmp_path / "f.webp")
        is False
    )


def test_a_png_claiming_a_huge_size_gives_false_and_no_files(tmp_path: Path):
    written, thumb, full = _derive(tmp_path, png_header_claiming(50_000, 50_000))

    assert written is False
    assert not thumb.exists()
    assert not full.exists()


def test_a_size_between_the_limit_and_twice_the_limit_is_also_rejected(tmp_path: Path):
    written, thumb, _ = _derive(tmp_path, png_header_claiming(10_000, 7_000))

    assert written is False
    assert not thumb.exists()


def test_the_global_warning_filter_is_left_alone(tmp_path: Path):
    filters_before = list(warnings.filters)

    _derive(tmp_path, png_header_claiming(10_000, 7_000))

    assert warnings.filters == filters_before


def test_a_size_just_above_the_limit_is_rejected(tmp_path: Path):
    written, _, _ = _derive(tmp_path, png_header_claiming(10_000, 6_001))

    assert written is False


@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")
def test_concurrent_calls_leave_warnings_and_the_pillow_limit_alone(tmp_path: Path):
    filters_before = list(warnings.filters)
    pillow_default_limit = 1024 * 1024 * 1024 // 4 // 3
    sources = {
        "photo.jpg": solid_image_bytes(64, 48),
        "between.png": png_header_claiming(10_000, 7_000),
        "above_pillow.png": png_header_claiming(10_000, 10_000),
        "bomb.png": png_header_claiming(50_000, 50_000),
    }
    for name, content in sources.items():
        (tmp_path / name).write_bytes(content)

    def derive(job: int) -> bool:
        name = list(sources)[job % len(sources)]
        return write_derivatives(
            tmp_path / name, tmp_path / f"{job}.thumb.webp", tmp_path / f"{job}.full.webp"
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(derive, range(200)))

    assert results == [job % len(sources) == 0 for job in range(200)]
    assert warnings.filters == filters_before
    assert Image.MAX_IMAGE_PIXELS == pillow_default_limit


def test_formats_outside_the_image_extensions_are_not_decoded(tmp_path: Path):
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), (10, 20, 30)).save(buffer, "TIFF")

    written, thumb, _ = _derive(tmp_path, buffer.getvalue())

    assert written is False
    assert not thumb.exists()


def test_the_decoded_formats_are_exactly_those_of_the_image_extensions():
    pillow_formats = Image.registered_extensions()

    assert {pillow_formats[f".{extension}"] for extension in IMAGE_EXTENSIONS} == set(
        SOURCE_FORMATS
    )


@pytest.mark.parametrize("fmt", ["BMP", "GIF", "PNG", "WEBP"])
def test_every_accepted_format_gives_derivatives(tmp_path: Path, fmt: str):
    written, _, _ = _derive(tmp_path, solid_image_bytes(40, 30, fmt=fmt))

    assert written is True


def test_derivatives_go_into_missing_folders(tmp_path: Path):
    source = tmp_path / "photo.jpg"
    source.write_bytes(solid_image_bytes(64, 48))
    thumb = tmp_path / "derived" / "1" / "thumb.webp"
    full = tmp_path / "derived" / "1" / "full.webp"

    assert write_derivatives(source, thumb, full) is True
    assert thumb.exists()
    assert full.exists()


def test_a_failed_write_keeps_the_previous_derivatives(tmp_path: Path, monkeypatch):
    _, thumb, full = _derive(tmp_path, solid_image_bytes(64, 48))
    previous = (thumb.read_bytes(), full.read_bytes())
    original_save = Image.Image.save

    def save_failing_for_full(image, fp, *args, **kwargs):
        if ".full.webp." in str(fp):
            raise OSError("disk full")
        return original_save(image, fp, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", save_failing_for_full)

    with pytest.raises(OSError, match="disk full"):
        _derive(tmp_path, solid_image_bytes(300, 200, color=(0, 0, 255)))

    assert (thumb.read_bytes(), full.read_bytes()) == previous
    assert sorted(path.name for path in thumb.parent.iterdir()) == ["full.webp", "thumb.webp"]


def test_transparency_is_kept(tmp_path: Path):
    _, thumb, full = _derive(
        tmp_path, solid_image_bytes(100, 80, fmt="PNG", mode="RGBA", color=(10, 200, 30, 0))
    )

    for output in (thumb, full):
        with Image.open(output) as image:
            assert "A" in image.getbands()
            assert image.convert("RGBA").getpixel((5, 5))[3] == 0


def test_the_first_frame_of_an_animated_gif_is_used(tmp_path: Path):
    written, thumb, _ = _derive(tmp_path, animated_gif_bytes(60, 40, [(255, 0, 0), (0, 0, 255)]))

    assert written is True
    with Image.open(thumb) as image:
        red, _, blue = image.convert("RGB").getpixel((10, 10))
    assert red > blue
    assert pytest.approx(red, abs=30) == 255
