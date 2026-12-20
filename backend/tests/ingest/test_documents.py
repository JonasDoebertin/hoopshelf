import io
import itertools
import os
import zipfile

import pytest
from builders.documents import docx_bytes, pdf_bytes, pdf_pages_bytes

from hoopshelf.ingest import documents
from hoopshelf.ingest.documents import (
    MAX_DOCX_ENTRIES,
    MAX_DOCX_PART_BYTES,
    MAX_DOCX_UNPACKED_BYTES,
    MAX_DOCX_XML_PART_BYTES,
    MAX_PAGES,
    MAX_PDF_SECONDS,
    MAX_TEXT_CHARS,
    DocumentText,
    read_document,
    read_docx,
    read_pdf,
)


def _write(tmp_path, name, content):
    path = tmp_path / name
    path.write_bytes(content)
    return path


def test_pdf_heading_is_the_largest_line(tmp_path):
    lines = [
        ("Herbstblätter – Autumn Leaves Set", 24),
        ("Material: Leinen, Stickvlies", 11),
        ("www.shop.example", 30),
    ]

    result = read_pdf(_write(tmp_path, "a.pdf", pdf_bytes(lines)))

    assert result.heading == "Herbstblätter – Autumn Leaves Set"
    assert result.page_count == 1
    assert "Leinen" in result.text


def test_lone_surrogates_from_a_font_map_become_replacement_characters(tmp_path):
    lines = [("Kissen X Set", 24), ("Garn X Farben", 11), ("Garn X Farben", 11)]
    content = pdf_bytes(lines, to_unicode={"X": "D83D"})

    result = read_pdf(_write(tmp_path, "a.pdf", content))

    assert result.heading == "Kissen \ufffd Set"
    assert "Garn \ufffd Farben" in result.text
    result.text.encode()


def test_document_text_never_holds_lone_surrogates():
    document = DocumentText(text="a\ud800b\udfffc", heading="\ud83d", page_count=None)

    assert (document.text, document.heading) == ("a\ufffdb\ufffdc", "\ufffd")


def test_pdf_metadata_title_is_the_fallback(tmp_path):
    content = pdf_bytes([("Zuerst sticken", 11), ("Dann waschen", 11)], title="Fox Instructions")

    assert read_pdf(_write(tmp_path, "a.pdf", content)).heading == "Fox Instructions"


def test_generated_metadata_title_is_ignored(tmp_path):
    content = pdf_bytes([("Zuerst sticken", 11)], title="Microsoft Word - Dokument1.docx")

    assert read_pdf(_write(tmp_path, "a.pdf", content)).heading is None


def test_pdf_reads_only_the_first_pages(tmp_path):
    content = pdf_bytes([("Seite", 11)], pages=MAX_PAGES + 10)

    result = read_pdf(_write(tmp_path, "a.pdf", content))

    assert result.page_count == MAX_PAGES + 10
    assert result.text.count("Seite") == MAX_PAGES


def test_pdf_text_is_capped(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "MAX_TEXT_CHARS", 30)
    content = pdf_bytes([("Seite mit etwas Text", 11)], pages=10)

    result = read_pdf(_write(tmp_path, "a.pdf", content))

    assert len(result.text) <= 30
    assert MAX_TEXT_CHARS == 200_000


def test_pdf_parsing_stops_after_the_time_budget_and_keeps_what_it_read(tmp_path):
    content = pdf_bytes([("Großer Titel", 24), ("Seite", 11)], pages=10)
    ticks = itertools.count(0, MAX_PDF_SECONDS * 2 / 5)

    result = read_pdf(_write(tmp_path, "a.pdf", content), clock=lambda: next(ticks))

    assert result.page_count == 10
    assert result.text.count("Seite") == 2
    assert result.heading == "Großer Titel"


def test_a_page_with_oversized_content_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "MAX_PDF_PAGE_CONTENT_BYTES", 300)
    content = pdf_pages_bytes(
        [[("Kurze Seite eins", 11)], [("Riesig " * 60, 11)], [("Kurze Seite drei", 11)]]
    )

    result = read_pdf(_write(tmp_path, "a.pdf", content))

    assert result.page_count == 3
    assert "eins" in result.text
    assert "Riesig" not in result.text
    assert "drei" in result.text


def test_page_content_is_capped_at_four_mebibytes():
    assert documents.MAX_PDF_PAGE_CONTENT_BYTES == 4 * 1024**2


def test_pdf_time_budget_is_twenty_seconds():
    assert MAX_PDF_SECONDS == 20


def test_hostile_pdf_gives_none(tmp_path):
    assert read_pdf(_write(tmp_path, "a.pdf", os.urandom(2000))) is None
    assert read_document(_write(tmp_path, "b.pdf", os.urandom(2000))) is None


def test_docx_text_and_heading(tmp_path):
    content = docx_bytes(
        [("Heading 1", "Anleitung Wichtel"), ("Normal", "Zuerst den Bart sticken.")],
        table_cells=["Garn 1321"],
    )

    result = read_docx(_write(tmp_path, "a.docx", content))

    assert result.heading == "Anleitung Wichtel"
    assert "Bart" in result.text
    assert "Garn 1321" in result.text
    assert result.page_count is None


def test_doc_files_are_not_read(tmp_path):
    assert read_document(_write(tmp_path, "a.doc", b"anything")) is None


def test_oversized_documents_are_not_read(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "MAX_DOCUMENT_BYTES", 10)

    assert read_document(_write(tmp_path, "a.pdf", pdf_bytes([("Titel", 11)]))) is None


_MAIN_DOCUMENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
)
_DEFAULT_TYPES = {
    "xml": "application/xml",
    "rels": "application/vnd.openxmlformats-package.relationships+xml",
    "png": "image/png",
    "bin": "application/octet-stream",
}


def _content_types_xml(*, padding: int = 0) -> bytes:
    defaults = "".join(
        f'<Default Extension="{extension}" ContentType="{content_type}"/>'
        for extension, content_type in _DEFAULT_TYPES.items()
    )
    return (
        '<?xml version="1.0"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        f"{defaults}{' ' * padding}</Types>"
    ).encode()


def _docx_archive(tmp_path, parts, content_types=None):
    path = tmp_path / "crafted.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        if content_types is not None:
            archive.writestr("[Content_Types].xml", content_types)
        for name, size in parts.items():
            archive.writestr(name, bytes(size))
    return path


def _docx_with_part(tmp_path, name, size):
    return _docx_archive(tmp_path, {name: size}, _content_types_xml())


def test_docx_with_an_oversized_media_part_is_not_parsed(tmp_path):
    path = _docx_with_part(tmp_path, "word/media/image1.png", MAX_DOCX_PART_BYTES + 1)

    assert path.stat().st_size < 100_000
    assert read_docx(path) is None
    assert read_document(path) is None


@pytest.mark.parametrize("name", ["word/document.xml", "word/_rels/document.xml.rels"])
def test_docx_with_an_oversized_xml_part_is_not_parsed(tmp_path, name):
    path = _docx_with_part(tmp_path, name, MAX_DOCX_XML_PART_BYTES + 1)

    assert read_docx(path) is None


def test_a_relationships_part_is_capped_by_name_whatever_its_content_type(tmp_path):
    name = "word/_rels/extra.xml.rels"
    source = zipfile.ZipFile(io.BytesIO(docx_bytes([("Normal", "Zuerst den Bart sticken.")])))
    path = tmp_path / "a.docx"
    with source, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for member in source.infolist():
            content = source.read(member)
            if member.filename == "[Content_Types].xml":
                content = content.replace(
                    b"</Types>",
                    f'<Override PartName="/{name}" ContentType="image/png"/></Types>'.encode(),
                )
            archive.writestr(member, content)
        archive.writestr(name, bytes(MAX_DOCX_XML_PART_BYTES + 1))

    assert read_docx(path) is None


def _real_docx_with_bin_part(tmp_path, content_type_of_bin_part):
    source = zipfile.ZipFile(io.BytesIO(docx_bytes([("Normal", "Zuerst den Bart sticken.")])))
    path = tmp_path / "a.docx"
    with source, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for member in source.infolist():
            content = source.read(member)
            if member.filename == "[Content_Types].xml":
                content = content.replace(
                    b"</Types>",
                    b'<Default Extension="bin" ContentType="application/octet-stream"/>'
                    + content_type_of_bin_part
                    + b"</Types>",
                )
            archive.writestr(member, content)
        archive.writestr("word/document.bin", b"<w:p/>" * (3 * 1024**2 // 6))
    return path


def test_an_xml_part_under_another_extension_is_capped_by_its_content_type(tmp_path):
    override = f'<Override PartName="/word/document.bin" ContentType="{_MAIN_DOCUMENT_TYPE}"/>'
    path = _real_docx_with_bin_part(tmp_path, override.encode())

    assert read_docx(path) is None


def test_a_large_part_with_a_binary_content_type_is_allowed(tmp_path):
    path = _real_docx_with_bin_part(tmp_path, b"")

    assert "Bart" in read_docx(path).text


def test_a_part_without_a_known_content_type_is_capped_as_xml(tmp_path):
    path = _write(tmp_path, "a.docx", docx_bytes([("Normal", "Zuerst den Bart sticken.")]))
    with zipfile.ZipFile(path, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/media/blob.xyz", bytes(MAX_DOCX_XML_PART_BYTES + 1))

    assert read_docx(path) is None


def test_xml_parts_are_capped_at_two_mebibytes():
    assert MAX_DOCX_XML_PART_BYTES == 2 * 1024**2


def test_a_docx_with_media_below_the_part_limit_is_read(tmp_path):
    path = _write(tmp_path, "a.docx", docx_bytes([("Normal", "Zuerst den Bart sticken.")]))
    with zipfile.ZipFile(path, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/media/image1.jpeg", bytes(MAX_DOCX_XML_PART_BYTES + 1))

    assert "Bart" in read_docx(path).text


def test_docx_without_content_types_is_not_parsed(tmp_path):
    assert read_docx(_docx_archive(tmp_path, {"word/document.xml": 10})) is None


def test_docx_with_oversized_content_types_is_not_parsed(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "MAX_DOCX_CONTENT_TYPES_BYTES", 2000)
    path = _docx_archive(tmp_path, {"word/document.xml": 10}, _content_types_xml(padding=2000))

    assert read_docx(path) is None


def test_content_types_are_capped_at_one_mebibyte():
    assert documents.MAX_DOCX_CONTENT_TYPES_BYTES == 1024**2


_LAUGHS = '<!ENTITY a "aaaaaaaaaa">' + "".join(
    f'<!ENTITY {chr(98 + level)} "' + f"&{chr(97 + level)};" * 10 + '">' for level in range(9)
)


@pytest.mark.parametrize(
    ("entities", "reference"),
    [('<!ENTITY x SYSTEM "file:///etc/passwd">', "&x;"), (_LAUGHS, "&j;")],
    ids=["external-entity", "entity-expansion"],
)
def test_entities_in_content_types_are_not_resolved(tmp_path, entities, reference):
    content_types = (
        f'<?xml version="1.0"?><!DOCTYPE Types [{entities}]>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        f'<Default Extension="xml" ContentType="{reference}"/></Types>'
    ).encode()
    path = _docx_archive(tmp_path, {"word/document.xml": 10}, content_types)

    assert read_docx(path) is None


def test_docx_with_too_many_members_is_not_parsed(tmp_path):
    parts = {f"part{number}.xml": 0 for number in range(MAX_DOCX_ENTRIES + 1)}

    assert read_docx(_docx_archive(tmp_path, parts, _content_types_xml())) is None


def test_docx_with_a_large_unpacked_total_is_not_parsed(tmp_path):
    parts = {
        f"media{number}.bin": MAX_DOCX_PART_BYTES
        for number in range(MAX_DOCX_UNPACKED_BYTES // MAX_DOCX_PART_BYTES + 1)
    }

    assert read_docx(_docx_archive(tmp_path, parts, _content_types_xml())) is None


def test_docx_text_is_capped(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "MAX_TEXT_CHARS", 40)
    content = docx_bytes([("Normal", "Zeile mit etwas Text")] * 20)

    result = read_docx(_write(tmp_path, "a.docx", content))

    assert len(result.text) <= 40


def test_multi_line_heading_keeps_a_space_between_lines(tmp_path):
    lines = [("Autumn Leaves", 24), ("Embroidery Set", 24), ("Material: Leinen", 11)]
    lines += [("Zuerst sticken", 11), ("Dann waschen", 11)]

    result = read_pdf(_write(tmp_path, "a.pdf", pdf_bytes(lines)))

    assert result.heading == "Autumn Leaves Embroidery Set"
