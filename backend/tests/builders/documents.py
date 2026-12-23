import io
from collections.abc import Mapping, Sequence

from docx import Document

_PAGE_HEIGHT = 842
_LEFT_MARGIN = 50
_TOP_MARGIN = 60
_LINE_GAP = 1.4


def pdf_bytes(
    lines: list[tuple[str, float]],
    *,
    title: str | None = None,
    pages: int = 1,
    to_unicode: Mapping[str, str] | None = None,
) -> bytes:
    """Hand-written minimal PDF: Helvetica with WinAnsiEncoding, one font size per line.

    to_unicode maps characters of the lines to the UTF-16 code units, as hex, that a text
    extractor should read for them, the way a font's ToUnicode map does.
    """
    return pdf_pages_bytes([lines] * pages, title=title, to_unicode=to_unicode)


def pdf_pages_bytes(
    pages: Sequence[list[tuple[str, float]]],
    *,
    title: str | None = None,
    to_unicode: Mapping[str, str] | None = None,
) -> bytes:
    """Like pdf_bytes, with its own lines on every page."""
    page_ids = [5 + 2 * index for index in range(len(pages))]
    to_unicode_id = 5 + 2 * len(pages)
    font = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding"
    if to_unicode:
        font += f" /ToUnicode {to_unicode_id} 0 R".encode()
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids ["
        + b" ".join(f"{page_id} 0 R".encode() for page_id in page_ids)
        + f"] /Count {len(pages)} >>".encode(),
        font + b" >>",
        _info_object(title),
    ]
    for page_id, lines in zip(page_ids, pages, strict=True):
        content = _content_stream(lines).encode("cp1252")
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 3 0 R >> >> " + f"/Contents {page_id + 1} 0 R >>".encode()
        )
        objects.append(_stream_object(content))
    if to_unicode:
        objects.append(_stream_object(_to_unicode_cmap(to_unicode)))
    return _serialize(objects)


def _stream_object(content: bytes) -> bytes:
    return f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream"


def _to_unicode_cmap(to_unicode: Mapping[str, str]) -> bytes:
    mappings = "\n".join(
        f"<{character.encode('cp1252').hex()}> <{code_units}>"
        for character, code_units in to_unicode.items()
    )
    return (
        "/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
        "/CMapName /Test def\n/CMapType 2 def\n"
        "1 begincodespacerange\n<00> <FF>\nendcodespacerange\n"
        f"{len(to_unicode)} beginbfchar\n{mappings}\nendbfchar\n"
        "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend"
    ).encode()


def docx_bytes(paragraphs: list[tuple[str, str]], *, table_cells: Sequence[str] = ()) -> bytes:
    document = Document()
    for style, text in paragraphs:
        document.add_paragraph(text, style=style)
    if table_cells:
        table = document.add_table(rows=1, cols=len(table_cells))
        for cell, text in zip(table.rows[0].cells, table_cells, strict=True):
            cell.text = text
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _content_stream(lines: list[tuple[str, float]]) -> str:
    commands = ["BT"]
    y = _PAGE_HEIGHT - _TOP_MARGIN
    for text, size in lines:
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        commands.append(f"/F1 {size} Tf 1 0 0 1 {_LEFT_MARGIN} {y:.1f} Tm ({escaped}) Tj")
        y -= size * _LINE_GAP
    commands.append("ET")
    return "\n".join(commands)


def _info_object(title: str | None) -> bytes:
    if title is None:
        return b"<< >>"
    return b"<< /Title <FEFF" + title.encode("utf-16-be").hex().upper().encode() + b"> >>"


def _serialize(objects: list[bytes]) -> bytes:
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_offset = len(output)
    output += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        output += f"{offset:010d} 00000 n \n".encode()
    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 4 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode()
    return bytes(output)
