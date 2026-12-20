import os
import zipfile

from builders.documents import docx_bytes, pdf_bytes

from hoopshelf.ingest import documents
from hoopshelf.ingest.documents import (
    MAX_DOCX_ENTRIES,
    MAX_DOCX_PART_BYTES,
    MAX_DOCX_UNPACKED_BYTES,
    MAX_PAGES,
    MAX_TEXT_CHARS,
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


def _docx_with_part(tmp_path, name, size):
    path = tmp_path / name
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", bytes(size))
    return path


def test_docx_with_an_oversized_part_is_not_parsed(tmp_path):
    path = _docx_with_part(tmp_path, "bomb.docx", MAX_DOCX_PART_BYTES + 1)

    assert path.stat().st_size < 100_000
    assert read_docx(path) is None
    assert read_document(path) is None


def test_docx_with_too_many_members_is_not_parsed(tmp_path):
    path = tmp_path / "many.docx"
    with zipfile.ZipFile(path, "w") as archive:
        for number in range(MAX_DOCX_ENTRIES + 1):
            archive.writestr(f"part{number}.xml", b"")

    assert read_docx(path) is None


def test_docx_with_a_large_unpacked_total_is_not_parsed(tmp_path):
    path = tmp_path / "total.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for number in range(MAX_DOCX_UNPACKED_BYTES // MAX_DOCX_PART_BYTES + 1):
            archive.writestr(f"part{number}.xml", bytes(MAX_DOCX_PART_BYTES))

    assert read_docx(path) is None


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
