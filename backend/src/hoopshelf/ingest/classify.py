from pathlib import PurePosixPath
from typing import Literal

import pyembroidery

FileKind = Literal["embroidery", "image", "instruction", "other"]

READABLE_EMBROIDERY_EXTENSIONS = frozenset(
    fmt["extension"]
    for fmt in pyembroidery.supported_formats()
    if fmt["category"] == "embroidery" and fmt.get("reader") is not None
) - {"dat"}
UNREADABLE_EMBROIDERY_EXTENSIONS = frozenset(
    {"art", "emb", "vip", "vp4", "csd", "jan", "pxf", "ofm"}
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
