import pytest

from hoopshelf.api import presenters
from hoopshelf.db.connection import transaction
from hoopshelf.db.patterns import delete_pattern_rows
from hoopshelf.settings.store import save_settings


@pytest.fixture(autouse=True)
def prefer_exp(client, conn_for_client):
    with transaction(conn_for_client):
        save_settings(conn_for_client, {"preferred_format": "EXP"})


def test_autumn_leaves_is_described_in_full(client, uploaded):
    pattern_id = uploaded("autumn_leaves")

    body = client.get(f"/api/patterns/{pattern_id}").json()

    assert body["title"] == "Herbstblätter – Autumn Leaves Set"
    [original] = body["zips"]
    assert original["name"] == "autumn_leaves.zip"
    assert original["other_pattern_count"] == 0
    assert len(body["designs"]) == 6
    assert [design["name"] for design in body["designs"]] == [
        "HB_ahorn_100",
        "HB_ahorn_130",
        "HB_eiche_100",
        "HB_eiche_130",
        "HB_eichel_100",
        "HB_eichel_130",
    ]
    for design in body["designs"]:
        assert design["files"][0]["format"] == "EXP"
        assert design["files"][0]["is_preferred"] is True
        assert [file["format"] for file in design["files"]] == ["EXP", "PES", "JEF", "DST"]
        assert design["thumb_url"].startswith(f"/api/images/{design['image_id']}/thumb?v=")
    assert body["title_suggestion"] == {
        "value": "Herbstblätter – Autumn Leaves Set",
        "source": "pdf_heading",
        "detail": "Herbstblätter – Autumn Leaves Set",
    }
    assert len(body["images"]) == 7
    assert [image["is_cover"] for image in body["images"]].count(True) == 1
    [instruction] = body["instructions"]
    assert instruction["document_type"] == "pdf"
    assert instruction["page_count"] == 1
    assert instruction["view_url"] == f"/api/files/{instruction['id']}/view"
    assert [file["name"] for file in body["other_files"]] == ["Lizenz_Nutzungsbedingungen.txt"]
    assert body["file_count"] == 27
    assert body["needs_look_count"] == 0
    assert body["duplicate_matches"] == []
    exp_bytes = sum(design["files"][0]["size_bytes"] for design in body["designs"])
    assert body["downloads"][0] == {
        "format": "EXP",
        "file_count": 6,
        "total_bytes": exp_bytes,
        "is_preferred": True,
    }
    assert [download["format"] for download in body["downloads"]] == ["EXP", "PES", "JEF", "DST"]
    assert body["hoop_sizes"] == ["10x10", "13x18"]


def test_school_alphabet_flags_the_misnamed_design(client, uploaded):
    pattern_id = uploaded("school_alphabet")

    body = client.get(f"/api/patterns/{pattern_id}").json()

    designs = {design["name"]: design for design in body["designs"]}
    assert len(designs) == 27
    assert body["needs_look_count"] == 2
    misnamed = designs["ABC_O"]
    assert misnamed["missing_formats"] == ["EXP", "VP3"]
    assert misnamed["needs_look"] is True
    assert misnamed["likely_match_design_id"] == designs["Schul_ABC_O"]["id"]
    assert designs["Schul_ABC_O"]["missing_formats"] == ["PES"]


def test_files_of_another_pattern_are_reported_as_duplicates(client, uploaded):
    uploaded("herbst_basics")
    pattern_id = uploaded("autumn_leaves")

    body = client.get(f"/api/patterns/{pattern_id}").json()

    [match] = body["duplicate_matches"]
    assert match["pattern"]["title"] == "Herbst Basics"
    assert {(file["design_name"], file["format"]) for file in match["files"]} == {
        ("HB_eiche_100", "EXP"),
        ("HB_eiche_100", "PES"),
        ("HB_eiche_100", "JEF"),
        ("HB_eiche_100", "DST"),
    }


def test_file_without_a_design_is_listed_by_its_kind(client, uploaded, conn_for_client):
    pattern_id = uploaded("autumn_leaves")
    moved_out = conn_for_client.execute(
        "SELECT id FROM files WHERE pattern_id = ? AND format = 'DST' ORDER BY id LIMIT 1",
        (pattern_id,),
    ).fetchone()["id"]
    with transaction(conn_for_client):
        conn_for_client.execute("UPDATE files SET design_id = NULL WHERE id = ?", (moved_out,))

    body = client.get(f"/api/patterns/{pattern_id}").json()

    assert moved_out in [file["id"] for file in body["other_files"]]
    assert body["file_count"] == 27
    assert next(d for d in body["downloads"] if d["format"] == "DST")["file_count"] == 5


def test_unknown_pattern_is_not_found(client):
    response = client.get("/api/patterns/999")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "pattern_not_found", "params": {}}}


def test_a_pattern_deleted_while_its_detail_is_read_is_described_as_it_was(
    client, uploaded, conn_for_client, monkeypatch
):
    pattern_id = uploaded("fox")
    read_pattern = presenters.get_pattern

    def read_then_delete(conn, wanted_id):
        row = read_pattern(conn, wanted_id)
        with transaction(conn_for_client):
            delete_pattern_rows(conn_for_client, wanted_id)
        return row

    monkeypatch.setattr(presenters, "get_pattern", read_then_delete)
    response = client.get(f"/api/patterns/{pattern_id}")

    assert response.status_code == 200
    assert response.json()["id"] == pattern_id
    assert len(response.json()["designs"]) == 1
