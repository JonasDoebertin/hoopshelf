import json
import tempfile
from collections import Counter

import pytest
from builders.documents import pdf_bytes
from builders.scenarios import autumn_leaves_zip, bernina_zip, school_alphabet_zip
from builders.zips import ZipBuilder

from hoopshelf.ingest import __main__ as inspect_command
from hoopshelf.ingest.__main__ import _preview_names, main


def _run(capsys, *argv) -> tuple[int, dict]:
    exit_code = main([str(arg) for arg in argv])
    return exit_code, json.loads(capsys.readouterr().out)


def test_lists_classified_files(tmp_path, capsys):
    archive = autumn_leaves_zip(tmp_path / "autumn.zip")

    exit_code, output = _run(capsys, archive)

    assert exit_code == 0
    assert len(output["files"]) == 27
    assert Counter(file["kind"] for file in output["files"]) == {
        "embroidery": 24,
        "image": 1,
        "instruction": 1,
        "other": 1,
    }
    assert output["skipped_system_files"] >= 2
    first = output["files"][0]
    assert list(first) == [
        "original_path",
        "stored_path",
        "kind",
        "format",
        "size_bytes",
        "sha256",
    ]
    formats = {file["format"] for file in output["files"] if file["kind"] == "embroidery"}
    assert formats == {"EXP", "PES", "JEF", "DST"}


def test_companions_are_listed_with_their_design(tmp_path, capsys):
    _, output = _run(capsys, bernina_zip(tmp_path / "bernina.zip"))

    companions = {design["name"]: sorted(design["companions"]) for design in output["designs"]}
    assert companions == {"Fox": ["Fox.bmp", "Fox.inf"], "Owl": ["Owl.bmp", "Owl.inf"]}
    kinds = {file["stored_path"]: file["kind"] for file in output["files"]}
    assert (kinds["Fox.bmp"], kinds["Preview.bmp"]) == ("other", "image")


def _scratch(tmp_path, monkeypatch):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    return scratch


def test_default_unpacks_into_a_temporary_folder(tmp_path, capsys, monkeypatch):
    scratch = _scratch(tmp_path, monkeypatch)
    archive = autumn_leaves_zip(tmp_path / "autumn.zip")

    _run(capsys, archive)

    assert list(scratch.iterdir()) == []


def test_temporary_folder_is_removed_after_an_error(tmp_path, capsys, monkeypatch):
    scratch = _scratch(tmp_path, monkeypatch)
    archive = ZipBuilder().add("../evil.pes", b"x").build(tmp_path / "evil.zip")

    exit_code, _ = _run(capsys, archive)

    assert exit_code == 1
    assert list(scratch.iterdir()) == []


def test_out_keeps_the_unpacked_files(tmp_path, capsys):
    archive = autumn_leaves_zip(tmp_path / "autumn.zip")
    out = tmp_path / "out"

    _, output = _run(capsys, archive, "--out", out)

    assert all((out / "files" / file["stored_path"]).is_file() for file in output["files"])


def test_reports_ingest_errors(tmp_path, capsys):
    archive = ZipBuilder().add("../evil.pes", b"x").build(tmp_path / "evil.zip")

    exit_code, output = _run(capsys, archive)

    assert exit_code == 1
    assert output["error"]["code"] == "unsafe_path"
    assert set(output["error"]) == {"code", "params"}


def test_suggests_the_folder_as_title(tmp_path, capsys):
    archive = ZipBuilder().add("Sewing-Machine/abc.pes", b"x").build(tmp_path / "download_8.zip")

    _, output = _run(capsys, archive)

    assert output["title"] == {
        "title": "Sewing Machine",
        "source": "folder_name",
        "detail": "Sewing-Machine",
    }


def test_requires_an_archive_argument():
    with pytest.raises(SystemExit):
        main([])


def test_rejects_a_non_empty_out_folder(tmp_path, capsys):
    archive = autumn_leaves_zip(tmp_path / "autumn.zip")
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("keep")

    with pytest.raises(SystemExit) as caught:
        main([str(archive), "--out", str(out)])

    assert caught.value.code == 2
    assert "not empty" in capsys.readouterr().err
    assert (out / "keep.txt").exists()


def test_rejects_a_missing_archive(tmp_path, capsys):
    with pytest.raises(SystemExit) as caught:
        main([str(tmp_path / "missing.zip")])

    assert caught.value.code == 2
    assert "does not exist" in capsys.readouterr().err


def test_reports_designs_and_title(tmp_path, capsys):
    archive = school_alphabet_zip(tmp_path / "abc.zip")
    out = tmp_path / "out"

    _, output = _run(capsys, archive, "--out", out)

    designs = {design["name"]: design for design in output["designs"]}
    assert len(designs) == 27
    flagged = {
        name for name, d in designs.items() if d["missing_formats"] or d["duplicate_formats"]
    }
    assert flagged == {"ABC_O", "Schul_ABC_O"}
    assert designs["ABC_O"]["likely_match"] == "Schul_ABC_O"
    assert designs["Schul_ABC_O"]["missing_formats"] == ["PES"]
    assert designs["Schul_ABC_A"]["formats"] == ["EXP", "PES", "VP3"]
    assert designs["Schul_ABC_A"]["preview_source"] is not None
    assert designs["Schul_ABC_A"]["stitch_count"] > 0
    assert len(list((out / "previews").glob("*.png"))) == 27
    assert len(output["motifs"]) == 27
    assert output["title"] == {"title": "Abc", "source": "zip_name", "detail": "abc.zip"}


def test_previews_are_not_written_without_out(tmp_path, capsys):
    archive = school_alphabet_zip(tmp_path / "abc.zip")

    _, output = _run(capsys, archive)

    assert output["designs"][0]["width_mm"] is not None
    assert list(tmp_path.glob("**/*.png")) == []


def test_preview_names_stay_unique():
    assert _preview_names(["Fox (A/B)", "Fox (A_B)", "fox (a\\b)"]) == [
        "Fox (A_B).png",
        "Fox (A_B) (2).png",
        "fox (a_b) (3).png",
    ]


def test_preferred_format_is_upper_cased(tmp_path, capsys):
    archive = school_alphabet_zip(tmp_path / "abc.zip")

    exit_code, _ = _run(capsys, archive, "--preferred-format", "dst")

    assert exit_code == 0


def test_title_comes_from_the_shallowest_pdf_with_a_heading(tmp_path, capsys):
    plain = pdf_bytes([("Nur Text", 11)])
    deep = pdf_bytes([("Tiefe Anleitung", 24), ("Text", 11), ("Text", 11)])
    top = pdf_bytes([("Oberste Anleitung", 24), ("Text", 11), ("Text", 11)])
    archive = (
        ZipBuilder()
        .add("a/b/deep.pdf", deep)
        .add("z/other.pdf", plain)
        .add("top.pdf", top)
        .build(tmp_path / "set.zip")
    )

    _, output = _run(capsys, archive)

    assert output["title"] == {
        "title": "Oberste Anleitung",
        "source": "pdf_heading",
        "detail": "Oberste Anleitung",
    }


def test_pdfs_after_the_first_heading_are_not_read(tmp_path, capsys, monkeypatch):
    heading_pdf = pdf_bytes([("Oberste Anleitung", 24), ("Text", 11), ("Text", 11)])
    archive = (
        ZipBuilder()
        .add("a.pdf", heading_pdf)
        .add("b.pdf", heading_pdf)
        .add("c.pdf", heading_pdf)
        .build(tmp_path / "set.zip")
    )
    read_paths = []
    original = inspect_command.read_document
    monkeypatch.setattr(
        inspect_command,
        "read_document",
        lambda path: read_paths.append(path.name) or original(path),
    )

    _run(capsys, archive)

    assert read_paths == ["a.pdf"]
