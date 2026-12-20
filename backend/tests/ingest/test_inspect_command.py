import json
from collections import Counter

import pytest
from builders.scenarios import autumn_leaves_zip
from builders.zips import ZipBuilder

from hoopshelf.ingest.__main__ import main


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


def test_default_unpacks_into_a_temporary_folder(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path / "scratch"))
    (tmp_path / "scratch").mkdir()
    archive = autumn_leaves_zip(tmp_path / "autumn.zip")

    _run(capsys, archive)

    assert list((tmp_path / "scratch").iterdir()) == []


def test_out_keeps_the_unpacked_files(tmp_path, capsys):
    archive = autumn_leaves_zip(tmp_path / "autumn.zip")
    out = tmp_path / "out"

    _, output = _run(capsys, archive, "--out", out)

    assert all((out / file["stored_path"]).is_file() for file in output["files"])


def test_reports_ingest_errors(tmp_path, capsys):
    archive = ZipBuilder().add("../evil.pes", b"x").build(tmp_path / "evil.zip")

    exit_code, output = _run(capsys, archive)

    assert exit_code == 1
    assert output["error"]["code"] == "unsafe_path"
    assert set(output["error"]) == {"code", "params"}


def test_requires_an_archive_argument():
    with pytest.raises(SystemExit):
        main([])
