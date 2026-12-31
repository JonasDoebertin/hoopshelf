import re
import time
import zipfile
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from math import hypot
from pathlib import Path, PurePosixPath

from docx import Document
from lxml import etree
from pypdf import PageObject, PdfReader

MAX_DOCUMENT_BYTES = 50 * 1024**2
MAX_PAGES = 50
MAX_TEXT_CHARS = 200_000
MAX_PDF_SECONDS = 20
MAX_PDF_PAGE_CONTENT_BYTES = 4 * 1024**2
MAX_DOCX_ENTRIES = 1000
MAX_DOCX_PART_BYTES = 20 * 1024**2
MAX_DOCX_XML_PART_BYTES = 2 * 1024**2
MAX_DOCX_CONTENT_TYPES_BYTES = 1024**2
MAX_DOCX_UNPACKED_BYTES = 100 * 1024**2
REPLACEMENT_CHARACTER = "\ufffd"

_MIN_HEADING_CHARS = 3
_MAX_HEADING_CHARS = 120
_SURROGATE = re.compile(r"[\ud800-\udfff]")
_LETTER = re.compile(r"[^\W\d_]")
_LINK = re.compile(r"https?://|www\.|\S+@\S+\.\S+", re.IGNORECASE)
_GENERATED_TITLE = re.compile(
    r"(\.(doc|docx|pdf|indd)$)|(^microsoft word)|(^untitled$)", re.IGNORECASE
)
_DOCX_HEADING_STYLES = ("Title", "Heading")
_DOCX_CONTENT_TYPES_PART = "[Content_Types].xml"
_DOCX_CONTENT_TYPES_NAMESPACE = "{http://schemas.openxmlformats.org/package/2006/content-types}"


@dataclass(frozen=True)
class DocumentText:
    """Text read from an instruction document, always encodable as UTF-8.

    Parsers can return lone surrogates from broken font maps; SQLite and file names refuse
    them, so they become U+FFFD.
    """

    text: str
    heading: str | None
    page_count: int | None

    def __post_init__(self) -> None:
        object.__setattr__(self, "text", _without_lone_surrogates(self.text))
        if self.heading is not None:
            object.__setattr__(self, "heading", _without_lone_surrogates(self.heading))


@dataclass(frozen=True)
class _ContentTypes:
    by_extension: dict[str, str]
    by_part_name: dict[str, str]

    def is_xml(self, member_name: str) -> bool:
        """Whether python-docx would parse the part as XML; unknown types count as XML."""
        if member_name.lower().endswith(".rels"):
            return True
        content_type = self.by_part_name.get(f"/{member_name}".lower()) or self.by_extension.get(
            PurePosixPath(member_name).suffix.removeprefix(".").lower()
        )
        return content_type is None or content_type.endswith("xml")


@dataclass
class _Chunk:
    size: float
    text: str


def _without_lone_surrogates(text: str) -> str:
    return _SURROGATE.sub(REPLACEMENT_CHARACTER, text)


def read_document(path: Path, name: str | None = None) -> DocumentText | None:
    """Read a PDF or DOCX; `name` tells its type while it is stored under another name."""
    extension = PurePosixPath(name or path.name).suffix.lower()
    if extension not in (".pdf", ".docx"):
        return None
    try:
        if path.stat().st_size > MAX_DOCUMENT_BYTES:
            return None
    except OSError:
        return None
    return read_pdf(path) if extension == ".pdf" else read_docx(path)


def read_pdf(path: Path, clock: Callable[[], float] = time.monotonic) -> DocumentText | None:
    """Read text and heading.

    Pages after MAX_PDF_SECONDS of parsing and pages whose decoded content exceeds
    MAX_PDF_PAGE_CONTENT_BYTES are left out.
    """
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
    Parts that python-docx parses as XML, judged by their content type as python-docx does,
    get a lower cap because parsing costs far more per byte than storing media.
    """
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        content_types = _read_content_types(archive)
    if content_types is None:
        return False
    return (
        len(members) <= MAX_DOCX_ENTRIES
        and all(
            member.file_size <= _docx_part_limit(member.filename, content_types)
            for member in members
        )
        and sum(member.file_size for member in members) <= MAX_DOCX_UNPACKED_BYTES
    )


def _read_content_types(archive: zipfile.ZipFile) -> _ContentTypes | None:
    try:
        member = archive.getinfo(_DOCX_CONTENT_TYPES_PART)
    except KeyError:
        return None
    if member.file_size > MAX_DOCX_CONTENT_TYPES_BYTES:
        return None
    no_entities = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    types = etree.fromstring(archive.read(member), no_entities)
    return _ContentTypes(
        by_extension={
            default.get("Extension", "").lower(): default.get("ContentType", "")
            for default in types.iter(f"{_DOCX_CONTENT_TYPES_NAMESPACE}Default")
        },
        by_part_name={
            override.get("PartName", "").lower(): override.get("ContentType", "")
            for override in types.iter(f"{_DOCX_CONTENT_TYPES_NAMESPACE}Override")
        },
    )


def _docx_part_limit(member_name: str, content_types: _ContentTypes) -> int:
    if content_types.is_xml(member_name):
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
        if collected >= MAX_TEXT_CHARS or clock() >= deadline:
            break
        page = reader.pages[page_number]
        if _decoded_content_bytes(page) > MAX_PDF_PAGE_CONTENT_BYTES:
            continue
        visitor = _chunk_collector(chunks) if page_number == 0 else None
        page_text = page.extract_text(visitor_text=visitor)
        texts.append(page_text)
        collected += len(page_text) + 1
    text = "\n".join(texts)[:MAX_TEXT_CHARS]
    heading = _largest_heading(chunks) or _metadata_heading(reader)
    return DocumentText(text=text, heading=heading, page_count=page_count)


def _decoded_content_bytes(page: PageObject) -> int:
    contents = page.get_contents()
    return len(contents.get_data()) if contents is not None else 0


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
