import json
import os

import pytest

from hoopshelf.api.schemas import PATTERN_TITLE_MAX_LENGTH
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import STEP_KEYS, create_job, get_job
from hoopshelf.db.patterns import list_zips
from hoopshelf.ingest import sets
from hoopshelf.main import prepare_storage

FORMATS = ["PES", "EXP", "DST", "JEF"]


@pytest.fixture
def autumn(client, uploaded):
    """The autumn set with everything a person can add to it."""
    pattern_id = uploaded("autumn_leaves")
    category_id = client.post("/api/categories", json={"name": "Seasons"}).json()["id"]
    changes = {"category_id": category_id, "tags": ["towel", "gift"], "notes": "Tear-away."}
    assert client.patch(f"/api/patterns/{pattern_id}", json=changes).status_code == 200
    return pattern_id


def detail(client, pattern_id):
    response = client.get(f"/api/patterns/{pattern_id}")
    assert response.status_code == 200, response.json()
    return response.json()


def motif_groups(pattern):
    return [motif["design_ids"] for motif in pattern["motifs"]]


def split(client, pattern_id, groups):
    return client.post(f"/api/patterns/{pattern_id}/split", json={"groups": groups})


def split_by_motif(client, pattern_id):
    response = split(client, pattern_id, motif_groups(detail(client, pattern_id)))
    assert response.status_code == 200, response.json()
    return [pattern["id"] for pattern in response.json()["patterns"]]


def merge(client, pattern_ids, *, main=None, title="Merged"):
    return client.post(
        "/api/patterns/merge",
        json={
            "pattern_ids": pattern_ids,
            "main_pattern_id": main or pattern_ids[0],
            "title": title,
        },
    )


def names(items):
    return [item["name"] for item in items]


def library_folders(paths):
    return sorted(entry.name for entry in paths.library_dir.iterdir() if entry.name[0] != ".")


def files_on_disk(paths, folder_name):
    root = paths.library_dir / folder_name
    return sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())


def assert_every_url_works(client, pattern):
    urls = [image[key] for image in pattern["images"] for key in ("thumb_url", "full_url")]
    urls += [design["thumb_url"] for design in pattern["designs"]]
    urls += [file["download_url"] for design in pattern["designs"] for file in design["files"]]
    urls += [file["download_url"] for file in pattern["instructions"] + pattern["other_files"]]
    urls += [
        file["page_preview"]["url"] for file in pattern["instructions"] if file["page_preview"]
    ]
    urls += [original["download_url"] for original in pattern["zips"]]
    assert [url for url in urls if client.get(url).status_code != 200] == []


def test_motifs_keep_their_sizes_together(client, autumn):
    pattern = detail(client, autumn)

    assert [motif["title"] for motif in pattern["motifs"]] == ["HB ahorn", "HB eiche", "HB eichel"]
    assert [len(group) for group in motif_groups(pattern)] == [2, 2, 2]
    assert [design["pattern_title"] for design in pattern["designs"]][:2] == [
        "HB ahorn 100",
        "HB ahorn 130",
    ]


def test_the_question_ends_with_the_answer(client, autumn, uploaded):
    assert detail(client, autumn)["asks_to_split"] is True
    assert detail(client, uploaded("fox"))["asks_to_split"] is False

    answered = client.patch(f"/api/patterns/{autumn}", json={"kept_as_set": True}).json()

    assert answered["asks_to_split"] is False


def test_saving_the_pattern_ends_the_question(client, autumn):
    saved = client.patch(f"/api/patterns/{autumn}", json={"status": "saved"}).json()

    assert saved["asks_to_split"] is False


def test_split_replaces_the_set_with_a_complete_pattern_per_motif(client, paths, autumn):
    before = detail(client, autumn)

    response = split(client, autumn, motif_groups(before))

    body = response.json()
    assert response.status_code == 200
    assert body["remaining"] is None
    assert client.get(f"/api/patterns/{autumn}").status_code == 404
    listed = client.get("/api/patterns").json()["items"]
    assert [item["title"] for item in listed] == ["HB ahorn", "HB eiche", "HB eichel"]
    assert [item["id"] for item in listed] == [item["id"] for item in body["patterns"]]
    ahorn = detail(client, listed[0]["id"])
    assert names(ahorn["designs"]) == ["HB_ahorn_100", "HB_ahorn_130"]
    assert ahorn["designs"][0]["stitch_count"] == before["designs"][0]["stitch_count"]
    assert (ahorn["status"], ahorn["asks_to_split"]) == ("to_review", False)
    assert (ahorn["category"]["name"], ahorn["notes"]) == ("Seasons", "Tear-away.")
    assert ahorn["tags"] == ["gift", "towel"]
    assert names(ahorn["instructions"]) == ["Herbst_Anleitung.pdf"]
    assert ahorn["instructions"][0]["page_preview"] is not None
    assert names(ahorn["other_files"]) == ["Lizenz_Nutzungsbedingungen.txt"]
    assert ahorn["title_suggestion"] == {
        "value": "HB ahorn",
        "source": "design_name",
        "detail": "HB_ahorn_100",
    }
    assert [image["kind"] for image in ahorn["images"]].count("photo") == 1
    assert ahorn["cover"]["id"] == ahorn["designs"][0]["image_id"]
    [original] = ahorn["zips"]
    assert (original["name"], original["other_pattern_count"]) == ("autumn_leaves.zip", 2)
    assert_every_url_works(client, ahorn)
    assert client.get("/api/patterns", params={"q": "Garnfarben"}).json()["total"] == 3


def test_split_leaves_one_folder_per_pattern_and_shares_the_disk_space(client, paths, autumn):
    new_ids = split_by_motif(client, autumn)

    folders = library_folders(paths)
    assert folders == [
        f"{title} ({new_id})"
        for title, new_id in zip(["HB ahorn", "HB eiche", "HB eichel"], new_ids, strict=True)
    ]
    assert files_on_disk(paths, folders[0]) == sorted(
        [f"files/HB_ahorn_{size}.{fmt.lower()}" for size in (100, 130) for fmt in FORMATS]
        + ["files/Herbst_Anleitung.pdf", "files/Herbst_Vorschau.jpg"]
        + ["files/Lizenz_Nutzungsbedingungen.txt", "original/autumn_leaves.zip"]
    )
    originals = [paths.pattern_original_dir(name) / "autumn_leaves.zip" for name in folders]
    assert len({original.stat().st_ino for original in originals}) == 1
    assert sorted(path.name for path in paths.previews_dir.iterdir()) == sorted(map(str, new_ids))


def test_split_copies_files_where_the_file_system_has_no_hard_links(
    client, paths, autumn, monkeypatch
):
    def refuse(*args, **kwargs):
        raise OSError("not supported")

    monkeypatch.setattr(os, "link", refuse)

    new_ids = split_by_motif(client, autumn)

    for new_id in new_ids:
        assert_every_url_works(client, detail(client, new_id))


def test_split_per_design_names_each_pattern_after_its_design(client, autumn):
    pattern = detail(client, autumn)

    response = split(client, autumn, [[design["id"]] for design in pattern["designs"]])

    assert [item["title"] for item in response.json()["patterns"]] == [
        design["pattern_title"] for design in pattern["designs"]
    ]


def test_taking_out_designs_leaves_the_others_in_the_set(client, paths, autumn):
    groups = motif_groups(detail(client, autumn))

    body = split(client, autumn, [groups[2]]).json()

    [taken] = body["patterns"]
    remaining = body["remaining"]
    assert taken["title"] == "HB eichel"
    assert remaining["id"] == autumn
    assert len(remaining["designs"]) == 4
    assert remaining["asks_to_split"] is False
    assert remaining["zips"][0]["other_pattern_count"] == 1
    assert_every_url_works(client, remaining)
    assert_every_url_works(client, detail(client, taken["id"]))
    folder = next(name for name in library_folders(paths) if name.endswith(f"({autumn})"))
    assert not any("eichel" in name for name in files_on_disk(paths, folder))
    assert client.get("/api/patterns", params={"q": "HB_eichel"}).json()["total"] == 1


def test_taking_out_the_design_on_the_cover_moves_the_cover(client, autumn):
    pattern = detail(client, autumn)
    design = pattern["designs"][0]
    client.patch(f"/api/patterns/{autumn}", json={"cover_image_id": design["image_id"]})

    remaining = split(client, autumn, [[design["id"]]]).json()["remaining"]

    assert remaining["cover"]["id"] in [image["id"] for image in remaining["images"]]


def test_designs_of_several_motifs_name_their_new_pattern_together(client, autumn):
    groups = motif_groups(detail(client, autumn))

    [taken] = split(client, autumn, [[*groups[0], groups[1][0]]]).json()["patterns"]

    assert taken["title"] == "HB ahorn, HB eiche 100"
    assert detail(client, taken["id"])["asks_to_split"] is False


@pytest.mark.parametrize(
    ("groups_of", "code"),
    [
        (lambda ids: [ids], "invalid_split"),
        (lambda ids: [ids[:2], ids[1:]], "invalid_split"),
        (lambda ids: [[ids[0], 999]], "invalid_split"),
        (lambda ids: [[]], "invalid_request"),
        (lambda ids: [], "invalid_request"),
    ],
)
def test_groups_that_make_no_sense_are_refused(client, paths, autumn, groups_of, code):
    before = library_folders(paths)
    design_ids = [design["id"] for design in detail(client, autumn)["designs"]]

    response = split(client, autumn, groups_of(design_ids))

    assert (response.status_code, response.json()["error"]["code"]) == (422, code)
    assert library_folders(paths) == before


def test_a_busy_pattern_is_neither_split_nor_merged(client, conn_for_client, autumn, uploaded):
    fox = uploaded("fox")
    with transaction(conn_for_client):
        create_job(
            conn_for_client, job_id="busy", kind="ingest", step_keys=STEP_KEYS, pattern_id=autumn
        )

    for response in (
        split(client, autumn, motif_groups(detail(client, autumn))),
        merge(client, [fox, autumn]),
    ):
        assert (response.status_code, response.json()["error"]["code"]) == (409, "pattern_busy")


def test_split_ends_a_request_to_the_ai_service_that_still_waits(client, conn_for_client, autumn):
    with transaction(conn_for_client):
        create_job(
            conn_for_client,
            job_id="ask",
            kind="ai_suggest",
            step_keys=("ai_suggestions",),
            pattern_id=autumn,
        )

    split_by_motif(client, autumn)

    assert get_job(conn_for_client, "ask").error["code"] == "discarded"


def test_parts_keep_the_suggestions_except_for_the_title(client, conn_for_client, autumn):
    suggestions = {
        "status": "ready",
        "error_code": None,
        "title": {"value": "Autumn", "state": "pending", "previous": None},
        "category": None,
        "tags": [{"value": "leaf", "state": "pending", "added": False}],
    }
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE patterns SET ai_state = ? WHERE id = ?", (json.dumps(suggestions), autumn)
        )

    ai = detail(client, split_by_motif(client, autumn)[0])["ai"]

    assert ai["title"] is None
    assert [tag["value"] for tag in ai["tags"]] == ["leaf"]


def test_a_failed_split_changes_nothing(client, conn_for_client, paths, autumn, monkeypatch):
    before, folders = detail(client, autumn), library_folders(paths)

    def fail(*args, **kwargs):
        raise RuntimeError("disk trouble")

    monkeypatch.setattr(sets, "set_pattern_tags", fail)
    with pytest.raises(RuntimeError):
        split_by_motif(client, autumn)

    assert detail(client, autumn) == before
    assert library_folders(paths) == folders
    assert [path.name for path in paths.previews_dir.iterdir()] == [str(autumn)]
    assert conn_for_client.execute("SELECT * FROM deleted_folders").fetchall() == []


def test_folders_of_a_split_that_was_cut_off_go_at_the_next_start(
    client, paths, autumn, monkeypatch
):
    folders = library_folders(paths)
    monkeypatch.setattr(sets, "_discard", lambda *args: None)
    monkeypatch.setattr(sets, "_insert", lambda *args: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        split_by_motif(client, autumn)
    assert len(library_folders(paths)) == 4

    prepare_storage(paths)

    assert library_folders(paths) == folders
    assert_every_url_works(client, detail(client, autumn))


def test_a_change_during_the_split_is_never_lost(client, paths, autumn, monkeypatch):
    write_folder = sets._write_folder

    def edit_meanwhile(*args):
        client.patch(f"/api/patterns/{autumn}", json={"notes": "Written just now."})
        write_folder(*args)

    monkeypatch.setattr(sets, "_write_folder", edit_meanwhile)

    response = split(client, autumn, motif_groups(detail(client, autumn)))

    assert response.json()["error"]["code"] == "pattern_busy"
    assert detail(client, autumn)["notes"] == "Written just now."
    assert len(library_folders(paths)) == 1


def test_deleting_one_part_leaves_the_zip_of_the_others(client, autumn):
    first, second, _ = split_by_motif(client, autumn)

    assert client.delete(f"/api/patterns/{first}").status_code == 204

    pattern = detail(client, second)
    assert pattern["zips"][0]["other_pattern_count"] == 1
    assert_every_url_works(client, pattern)


def test_uploading_a_split_zip_again_names_every_part(client, conn_for_client, tmp_path, autumn):
    [original] = list_zips(conn_for_client, autumn)
    new_ids = split_by_motif(client, autumn)

    response = client.post(
        "/api/uploads",
        params={"filename": "again.zip"},
        content=(tmp_path / "zips" / "autumn_leaves.zip").read_bytes(),
    )

    body = response.json()
    assert (response.status_code, body["outcome"]) == (200, "duplicate_zip")
    assert [existing["id"] for existing in body["existing"]] == new_ids
    assert body["uploaded_at"] == original["uploaded_at"]


def test_merge_combines_everything_and_keeps_every_zip(client, paths, autumn, uploaded):
    alphabet = uploaded("school_alphabet")
    client.patch(f"/api/patterns/{alphabet}", json={"tags": ["Gift", "kids"], "notes": "Satin."})
    main = detail(client, autumn)

    response = merge(client, [alphabet, autumn], main=autumn, title="  Everything ")

    assert response.status_code == 201, response.json()
    merged = detail(client, response.json()["id"])
    assert (merged["title"], merged["status"]) == ("Everything", "saved")
    assert (merged["category"]["name"], merged["created_at"]) == ("Seasons", main["created_at"])
    assert merged["tags"] == ["gift", "kids", "towel"]
    assert merged["notes"] == "Tear-away.\n\nSatin."
    assert len(merged["designs"]) == 6 + 27
    assert merged["file_count"] == main["file_count"] + 81
    assert names(merged["zips"]) == ["autumn_leaves.zip", "school_alphabet.zip"]
    [cover] = [image for image in merged["images"] if image["is_cover"]]
    assert cover["kind"] == "photo"
    assert_every_url_works(client, merged)
    assert client.get("/api/library/summary").json()["pattern_count"] == 1
    assert library_folders(paths) == [f"Everything ({merged['id']})"]
    assert [path.name for path in paths.previews_dir.iterdir()] == [str(merged["id"])]


def test_merging_the_parts_of_a_split_restores_the_set(client, paths, autumn):
    before = detail(client, autumn)
    parts = split_by_motif(client, autumn)

    merged = detail(client, merge(client, parts).json()["id"])

    for key in ("file_count", "notes", "tags", "category", "downloads"):
        assert merged[key] == before[key]
    for key in ("designs", "instructions", "other_files", "zips"):
        assert names(merged[key]) == names(before[key])
    assert len(merged["images"]) == len(before["images"])
    assert_every_url_works(client, merged)


def test_a_merged_set_gives_each_part_its_own_zip_back(client, autumn, uploaded):
    fox = uploaded("fox")
    merged_id = merge(client, [autumn, fox]).json()["id"]

    parts = [detail(client, part) for part in split_by_motif(client, merged_id)]

    by_title = {part["title"]: part for part in parts}
    assert names(by_title["FX 0423"]["zips"]) == ["fox.zip"]
    assert by_title["FX 0423"]["instructions"] == []
    assert names(by_title["HB eiche"]["zips"]) == ["autumn_leaves.zip"]
    assert len(by_title["HB eiche"]["instructions"]) == 1


def split_by_zip(client, pattern_id):
    groups = [entry["design_ids"] for entry in detail(client, pattern_id)["designs_by_zip"]]
    return client.post(
        f"/api/patterns/{pattern_id}/split", json={"groups": groups, "named_after": "zips"}
    )


def zip_titles(pattern):
    return [entry["title"] for entry in pattern["designs_by_zip"]]


def test_splitting_by_zip_gives_the_merged_patterns_back(client, autumn, uploaded):
    fox = uploaded("fox")
    client.patch(f"/api/patterns/{fox}", json={"title": "Fox in the Woods"})
    autumn_title = detail(client, autumn)["title"]
    merged = detail(client, merge(client, [autumn, fox]).json()["id"])
    assert zip_titles(merged) == [autumn_title, "Fox in the Woods"]

    response = split_by_zip(client, merged["id"])

    assert response.status_code == 200, response.json()
    assert response.json()["remaining"] is None
    parts = [detail(client, pattern["id"]) for pattern in response.json()["patterns"]]
    assert [(part["title"], len(part["designs"])) for part in parts] == [
        (autumn_title, 6),
        ("Fox in the Woods", 1),
    ]
    assert [names(part["zips"]) for part in parts] == [["autumn_leaves.zip"], ["fox.zip"]]
    assert {part["status"] for part in parts} == {"to_review"}
    assert parts[1]["title_suggestion"] == {
        "value": "Fox",
        "source": "zip_name",
        "detail": "fox.zip",
    }


def test_zips_keep_their_titles_when_a_set_is_merged_again(client, autumn, uploaded):
    fox = uploaded("fox")
    gnome = uploaded("christmas_gnome")
    client.patch(f"/api/patterns/{fox}", json={"title": "Fox in the Woods"})
    client.patch(f"/api/patterns/{gnome}", json={"title": "Gnome"})
    animals = merge(client, [fox, autumn], title="Animals").json()["id"]

    merged = detail(client, merge(client, [gnome, animals]).json()["id"])

    assert zip_titles(merged)[:2] == ["Gnome", "Fox in the Woods"]


def test_a_zip_shared_by_several_merged_patterns_goes_by_its_name(client, autumn, uploaded):
    parts = split_by_motif(client, autumn)
    fox = uploaded("fox")

    merged = detail(client, merge(client, [*parts, fox]).json()["id"])

    assert zip_titles(merged)[0] == "Autumn Leaves"
    assert len(merged["designs_by_zip"][0]["design_ids"]) == 6


def test_a_design_belongs_to_the_zip_most_of_its_files_came_in(client, autumn, uploaded):
    fox = uploaded("fox")
    merged = detail(client, merge(client, [autumn, fox]).json()["id"])
    [fox_id] = merged["designs_by_zip"][1]["design_ids"]
    leaf = next(design for design in merged["designs"] if design["id"] != fox_id)

    response = client.patch(f"/api/files/{leaf['files'][0]['id']}", json={"design_id": fox_id})

    assert response.status_code == 200, response.json()
    assert response.json()["designs_by_zip"] == merged["designs_by_zip"]


def test_parts_named_after_zips_hold_the_designs_of_one_zip(client, autumn, uploaded):
    merged = detail(client, merge(client, [autumn, uploaded("fox")]).json()["id"])

    response = client.post(
        f"/api/patterns/{merged['id']}/split",
        json={"groups": motif_groups(merged), "named_after": "zips"},
    )

    assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid_split")


def test_same_names_are_numbered_when_patterns_merge(client, paths, autumn, uploaded):
    """Both archives hold a design HB_eiche_100 with the same file names."""
    basics = uploaded("herbst_basics")

    merged = detail(client, merge(client, [autumn, basics]).json()["id"])

    assert "HB_eiche_100" in names(merged["designs"])
    assert "HB_eiche_100 (2)" in names(merged["designs"])
    stored = files_on_disk(paths, library_folders(paths)[0])
    assert {"files/HB_eiche_100.exp", "files/HB_eiche_100 (2).exp"} <= set(stored)
    assert_every_url_works(client, merged)


def test_originals_of_the_same_name_are_both_kept(client, conn_for_client, uploaded, paths):
    fox = uploaded("fox")
    gnome = uploaded("christmas_gnome")
    folder = next(name for name in library_folders(paths) if name.endswith(f"({gnome})"))
    original = paths.pattern_original_dir(folder)
    (original / "christmas_gnome.zip").rename(original / "FOX.zip")
    with transaction(conn_for_client):
        conn_for_client.execute(
            "UPDATE pattern_zips SET name = 'FOX.zip' WHERE pattern_id = ?", (gnome,)
        )

    merged = detail(client, merge(client, [fox, gnome]).json()["id"])

    assert names(merged["zips"]) == ["fox.zip", "FOX (2).zip"]
    assert_every_url_works(client, merged)


@pytest.mark.parametrize(
    "changes",
    [
        {"pattern_ids": [1]},
        {"pattern_ids": [1, 1]},
        {"main_pattern_id": 3},
        {"title": "  "},
        {"title": "x" * (PATTERN_TITLE_MAX_LENGTH + 1)},
    ],
)
def test_merge_requests_that_make_no_sense_are_refused(client, changes):
    body = {"pattern_ids": [1, 2], "main_pattern_id": 1, "title": "Set"} | changes

    response = client.post("/api/patterns/merge", json=body)

    assert (response.status_code, response.json()["error"]["code"]) == (422, "invalid_request")


def test_merging_a_deleted_pattern_changes_nothing(client, autumn):
    response = merge(client, [autumn, 999])

    assert (response.status_code, response.json()["error"]["code"]) == (404, "pattern_not_found")
    assert detail(client, autumn)["id"] == autumn


def test_a_file_missing_in_the_library_does_not_stop_the_split(client, paths, autumn):
    folder = library_folders(paths)[0]
    (paths.pattern_files_dir(folder) / "HB_eiche_100.pes").unlink()

    parts = split_by_motif(client, autumn)

    assert len(detail(client, parts[1])["designs"]) == 2


def run_ai_requests(client, ai_service):
    """Run the waiting jobs; the text and the number of images of each request they sent."""
    ai_service.requests.clear()
    client.app.state.worker.run_pending()
    contents = [request["body"]["messages"][1]["content"] for request in ai_service.requests]
    return [
        (content[0]["text"], sum(part["type"] == "image_url" for part in content))
        for content in contents
    ]


def ask_again(client, pattern_id, ai_service):
    assert client.post(f"/api/patterns/{pattern_id}/suggestions").status_code == 202
    [request] = run_ai_requests(client, ai_service)
    return request


SET_ONLY = ("autumn_leaves.zip", "Herbst_Vorschau.jpg", "Herbst_Anleitung.pdf", "Garnfarben")


def test_the_ai_service_is_asked_about_each_new_pattern_alone(
    client, autumn, ai_service, enable_ai
):
    enable_ai(ai_service.url)
    text, image_count = ask_again(client, autumn, ai_service)
    assert all(name in text for name in SET_ONLY)

    parts = split_by_motif(client, autumn)

    assert [detail(client, part)["ai"] for part in parts] == [None, None, None]
    requests = run_ai_requests(client, ai_service)
    assert len(requests) == 3
    for part, (text, image_count) in zip(parts, requests, strict=True):
        own = names(detail(client, part)["designs"])
        others = {
            name
            for other in parts
            if other != part
            for name in names(detail(client, other)["designs"])
        }
        assert all(f"- {name}:" in text for name in own)
        assert not [name for name in others if f"- {name}:" in text]
        assert not [name for name in SET_ONLY if name in text]
        assert image_count == len(own)
        assert detail(client, part)["ai"]["status"] == "ready"


def test_the_rest_of_a_set_is_not_asked_about_but_goes_alone_from_then_on(
    client, autumn, ai_service, enable_ai
):
    enable_ai(ai_service.url)
    taken = motif_groups(detail(client, autumn))[0]

    split(client, autumn, [taken])

    assert len(run_ai_requests(client, ai_service)) == 1
    text, _ = ask_again(client, autumn, ai_service)
    assert not [name for name in SET_ONLY if name in text]


def test_a_part_with_a_whole_zip_goes_with_its_photos_and_instructions(
    client, autumn, uploaded, ai_service, enable_ai
):
    merged = merge(client, [autumn, uploaded("fox")]).json()["id"]
    enable_ai(ai_service.url)

    split_by_zip(client, merged)

    (autumn_text, image_count), (fox_text, _) = run_ai_requests(client, ai_service)
    assert all(name in autumn_text for name in SET_ONLY)
    assert image_count == 4
    assert "fox.zip" in fox_text
    assert not [name for name in SET_ONLY if name in fox_text]


def test_photos_count_again_once_all_parts_are_merged(client, autumn, ai_service, enable_ai):
    parts = split_by_motif(client, autumn)
    enable_ai(ai_service.url)

    two = merge(client, parts[:2]).json()["id"]
    text, _ = ask_again(client, two, ai_service)
    assert not [name for name in SET_ONLY if name in text]

    everything = merge(client, [two, parts[2]]).json()["id"]
    text, _ = ask_again(client, everything, ai_service)
    assert all(name in text for name in SET_ONLY)
