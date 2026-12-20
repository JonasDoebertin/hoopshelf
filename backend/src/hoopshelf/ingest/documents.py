import re
import time
import zipfile
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from math import hypot
from pathlib import Path

from docx import Document
from pypdf import PdfReader

MAX_DOCUMENT_BYTES = 50 * 1024**2
MAX_PAGES = 50
MAX_TEXT_CHARS = 200_000
MAX_PDF_SECONDS = 20
MAX_DOCX_ENTRIES = 1000
MAX_DOCX_PART_BYTES = 20 * 1024**2
MAX_DOCX_XML_PART_BYTES = 2 * 1024**2
MAX_DOCX_UNPACKED_BYTES = 100 * 1024**2

_MIN_HEADING_CHARS = 3
_MAX_HEADING_CHARS = 120
_LETTER = re.compile(r"[^\W\d_]")
_LINK = re.compile(r"https?://|www\.|\S+@\S+\.\S+", re.IGNORECASE)
_GENERATED_TITLE = re.compile(
    r"(\.(doc|docx|pdf|indd)$)|(^microsoft word)|(^untitled$)", re.IGNORECASE
)
_DOCX_HEADING_STYLES = ("Title", "Heading")
_DOCX_XML_SUFFIXES = (".xml", ".rels")


@dataclass(frozen=True)
class DocumentText:
    text: str
    heading: str | None
    page_count: int | None


@dataclass
class _Chunk:
    size: float
    text: str


def read_document(path: Path) -> DocumentText | None:
    extension = path.suffix.lower()
    if extension not in (".pdf", ".docx"):
        return None
    try:
        if path.stat().st_size > MAX_DOCUMENT_BYTES:
            return None
    except OSError:
        return None
    return read_pdf(path) if extension == ".pdf" else read_docx(path)


def read_pdf(path: Path, clock: Callable[[], float] = time.monotonic) -> DocumentText | None:
    """Read text and heading; pages after MAX_PDF_SECONDS of parsing are left out."""
    try:
        return _parse_pdf(path, clock)
    except Exception:  # noqa: BLE001  (parsers raise anything on hostile input)
        return None


def read_docx(path: Path) -> DocumentText | None:
    try:
        if not _is_plausibly_sized(path):
            return None
        return _parse_docx(path)
    except Exception:  # noqa: BLE001  (parsers raise anything on hostile input)
        return None


def _is_plausibly_sized(path: Path) -> bool:
    """Reject archives whose declared sizes promise a decompression bomb or a slow parse.

    zipfile stops reading a member at its declared size, so the declared sizes bound the parse.
    XML parts get a lower cap because parsing costs far more per byte than storing media.
    """
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
    return (
        len(members) <= MAX_DOCX_ENTRIES
        and all(member.file_size <= _docx_part_limit(member.filename) for member in members)
        and sum(member.file_size for member in members) <= MAX_DOCX_UNPACKED_BYTES
    )


def _docx_part_limit(name: str) -> int:
    if name.lower().endswith(_DOCX_XML_SUFFIXES):
        return MAX_DOCX_XML_PART_BYTES
    return MAX_DOCX_PART_BYTES


def _parse_pdf(path: Path, clock: Callable[[], float]) -> DocumentText | None:
    deadline = clock() + MAX_PDF_SECONDS
    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(""):
        return None
    page_count = len(reader.pages)
    chunks: list[_Chunk] = []
    texts: list[str] = []
    collected = 0
    for page_number in range(min(page_count, MAX_PAGES)):
        visitor = _chunk_collector(chunks) if page_number == 0 else None
        page_text = reader.pages[page_number].extract_text(visitor_text=visitor)
        texts.append(page_text)
        collected += len(page_text) + 1
        if collected >= MAX_TEXT_CHARS or clock() >= deadline:
            break
    text = "\n".join(texts)[:MAX_TEXT_CHARS]
    heading = _largest_heading(chunks) or _metadata_heading(reader)
    return DocumentText(text=text, heading=heading, page_count=page_count)


def _chunk_collector(chunks: list[_Chunk]):
    def collect(text, cm, tm, font_dict, font_size) -> None:
        if font_size is None:
            return
        if not text.strip():
            if chunks:
                chunks[-1].text += " "
            return
        scale = hypot(tm[0], tm[1]) * hypot(cm[0], cm[1])
        size = round(font_size * scale * 2) / 2
        if chunks and chunks[-1].size == size:
            chunks[-1].text += text
        else:
            chunks.append(_Chunk(size, text))

    return collect


def _largest_heading(chunks: list[_Chunk]) -> str | None:
    if not chunks:
        return None
    runs_per_size = Counter(chunk.size for chunk in chunks)
    common_size = max(runs_per_size, key=lambda size: (runs_per_size[size], -size))
    candidates = [
        (chunk.size, _collapse(chunk.text))
        for chunk in chunks
        if chunk.size > common_size and _is_heading_candidate(_collapse(chunk.text))
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda candidate: candidate[0])[1]


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _is_heading_candidate(text: str) -> bool:
    return (
        _MIN_HEADING_CHARS <= len(text) <= _MAX_HEADING_CHARS
        and len(_LETTER.findall(text)) >= 2
        and not _LINK.search(text)
    )


def _metadata_heading(reader: PdfReader) -> str | None:
    title = reader.metadata.title if reader.metadata else None
    if not isinstance(title, str):
        return None
    title = _collapse(title)
    if not title or _GENERATED_TITLE.search(title):
        return None
    return title


def _parse_docx(path: Path) -> DocumentText:
    document = Document(str(path))
    heading = next(
        (
            paragraph.text.strip()
            for paragraph in document.paragraphs
            if paragraph.text.strip() and _is_heading_style(paragraph.style)
        ),
        None,
    )
    return DocumentText(text=_docx_text(document), heading=heading, page_count=None)


def _docx_text(document) -> str:
    kept: list[str] = []
    length = 0
    for line in _docx_lines(document):
        if not line.strip():
            continue
        kept.append(line)
        length += len(line) + 1
        if length >= MAX_TEXT_CHARS:
            break
    return "\n".join(kept)[:MAX_TEXT_CHARS]


def _docx_lines(document) -> Iterator[str]:
    for paragraph in document.paragraphs:
        yield paragraph.text
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                yield cell.text


def _is_heading_style(style) -> bool:
    return style is not None and style.name.startswith(_DOCX_HEADING_STYLES)
