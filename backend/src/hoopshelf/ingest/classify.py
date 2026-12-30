from pathlib import PurePosixPath
from typing import Literal

import pyembroidery

FileKind = Literal["embroidery", "image", "instruction", "other"]

_TOO_GENERIC_EXTENSIONS = frozenset({"dat", "nc", "g", "g-code"})


def _extensions_of(embroidery_format: dict) -> tuple[str, ...]:
    extensions = embroidery_format.get("extensions", embroidery_format["extension"])
    if isinstance(extensions, str):
        extensions = (extensions,)
    return tuple(extension.removeprefix(".").lower() for extension in extensions)


READABLE_EMBROIDERY_EXTENSIONS = (
    frozenset(
        extension
        for fmt in pyembroidery.supported_formats()
        if fmt["category"] == "embroidery" and fmt.get("reader") is not None
        for extension in _extensions_of(fmt)
    )
    - _TOO_GENERIC_EXTENSIONS
)
UNREADABLE_EMBROIDERY_EXTENSIONS = frozenset(
    {"art", "art70", "art80", "art90", "emb", "vip", "vp4", "csd", "jan", "pxf", "ofm"}
)
EMBROIDERY_EXTENSIONS = READABLE_EMBROIDERY_EXTENSIONS | UNREADABLE_EMBROIDERY_EXTENSIONS
IMAGE_EXTENSIONS = frozenset({"jpg", "jpeg", "png", "gif", "webp", "bmp"})
INSTRUCTION_EXTENSIONS = frozenset({"pdf", "docx", "doc"})


def classify_file(name: str) -> tuple[FileKind, str | None]:
    extension = PurePosixPath(name).suffix.removeprefix(".").lower()
    if extension in EMBROIDERY_EXTENSIONS:
        return "embroidery", extension.upper()
    if extension in IMAGE_EXTENSIONS:
        return "image", None
    if extension in INSTRUCTION_EXTENSIONS:
        return "instruction", None
    return "other", None


def is_pdf(name: str) -> bool:
    return PurePosixPath(name).suffix.lower() == ".pdf"
