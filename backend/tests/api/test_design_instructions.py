import pytest

from hoopshelf.ai.job import collect_request
from hoopshelf.settings.store import load_settings


@pytest.fixture
def pattern_id(uploaded):
    return uploaded("fruit_minis")


def detail(client, pattern_id):
    return client.get(f"/api/patterns/{pattern_id}").json()


def names(files):
    return [file["name"] for file in files]


def instructions_by_design(pattern):
    return {design["name"]: names(design["instructions"]) for design in pattern["designs"]}


def design(pattern, name):
    return next(entry for entry in pattern["designs"] if entry["name"] == name)


def move(client, file_id, design_id):
    response = client.patch(f"/api/files/{file_id}", json={"design_id": design_id})
    assert response.status_code == 200, response.json()
    return response.json()


def split(client, pattern):
    groups = [[entry["id"]] for entry in pattern["designs"]]
    response = client.post(f"/api/patterns/{pattern['id']}/split", json={"groups": groups})
    assert response.status_code == 200, response.json()
    return [detail(client, part["id"]) for part in response.json()["patterns"]]


def test_an_upload_sorts_instructions_to_their_designs(client, pattern_id):
    pattern = detail(client, pattern_id)

    assert names(pattern["instructions"]) == ["Manual.pdf"]
    assert instructions_by_design(pattern) == {"Apple": ["_Overview.pdf"], "Pear": ["Pear.pdf"]}
    assert names(design(pattern, "Pear")["files"]) == ["Pear.pes", "Pear.exp"]
    assert design(pattern, "Pear")["instructions"][0]["view_url"]
    assert pattern["other_files"] == []


def test_the_instruction_of_one_design_does_not_name_the_set(client, pattern_id):
    assert detail(client, pattern_id)["title"] == "Fruit Minis"


def test_format_downloads_leave_instructions_out(client, pattern_id):
    pattern = detail(client, pattern_id)

    assert {entry["format"]: entry["file_count"] for entry in pattern["downloads"]} == {
        "PES": 2,
        "EXP": 2,
    }


def test_an_instruction_downloads_under_its_own_name(client, pattern_id):
    sheet = design(detail(client, pattern_id), "Apple")["instructions"][0]

    response = client.get(sheet["download_url"])

    assert 'filename="_Overview.pdf"' in response.headers["content-disposition"]


def test_an_instruction_moves_to_the_pattern_and_to_another_design(client, pattern_id):
    before = detail(client, pattern_id)
    apple, pear = design(before, "Apple"), design(before, "Pear")
    sheet = pear["instructions"][0]

    general = move(client, sheet["id"], None)
    assert sorted(names(general["instructions"])) == ["Manual.pdf", "Pear.pdf"]
    assert instructions_by_design(general) == {"Apple": ["_Overview.pdf"], "Pear": []}

    moved = move(client, sheet["id"], apple["id"])
    assert sorted(instructions_by_design(moved)["Apple"]) == ["Pear.pdf", "_Overview.pdf"]
    assert design(moved, "Apple")["thumb_url"] == apple["thumb_url"]


def test_instructions_follow_the_last_file_of_their_design(client, pattern_id):
    pattern = detail(client, pattern_id)
    apple, pear = design(pattern, "Apple"), design(pattern, "Pear")

    for file in pear["files"]:
        pattern = move(client, file["id"], apple["id"])

    assert names(pattern["designs"]) == ["Apple"]
    assert sorted(names(pattern["instructions"])) == ["Manual.pdf", "Pear.pdf", "_Overview.pdf"]


def test_instructions_stay_with_the_pattern_when_their_design_is_deleted(client, uploaded):
    pattern = detail(client, uploaded("fruit_minis"))

    for file in design(pattern, "Pear")["files"]:
        assert client.delete(f"/api/files/{file['id']}").status_code == 200

    after = detail(client, pattern["id"])
    assert names(after["designs"]) == ["Apple"]
    assert "Pear.pdf" in names(after["instructions"])


def test_a_split_gives_each_part_its_own_and_the_general_instructions(client, pattern_id):
    parts = split(client, detail(client, pattern_id))

    shown = {part["title"]: sorted(names(part["instructions"])) for part in parts}
    assert shown == {
        "Apple": ["Manual.pdf", "_Overview.pdf"],
        "Pear": ["Manual.pdf", "Pear.pdf"],
    }
    assert all(part["designs"][0]["instructions"] == [] for part in parts)


def test_a_merge_brings_instructions_back_to_their_designs(client, pattern_id):
    ids = [part["id"] for part in split(client, detail(client, pattern_id))]

    response = client.post(
        "/api/patterns/merge",
        json={"pattern_ids": ids, "main_pattern_id": ids[0], "title": "Fruit"},
    )

    assert response.status_code == 201, response.json()
    merged = detail(client, response.json()["id"])
    assert names(merged["instructions"]) == ["Manual.pdf"]
    assert instructions_by_design(merged) == {"Apple": ["_Overview.pdf"], "Pear": ["Pear.pdf"]}


def test_the_search_finds_the_text_of_a_design_instruction(client, pattern_id):
    items = client.get("/api/patterns", params={"q": "pear sheet"}).json()["items"]

    assert [item["id"] for item in items] == [pattern_id]


def test_the_ai_service_reads_only_instructions_for_the_whole_pattern(
    client, conn_for_client, paths, pattern_id
):
    def request_for(some_pattern_id):
        settings = load_settings(conn_for_client)
        return collect_request(conn_for_client, paths, settings, some_pattern_id)

    of_set = request_for(pattern_id)
    assert "Fruit Minis" in of_set.instruction_text
    assert "sheet" not in of_set.instruction_text
    assert of_set.other_file_names == ("Manual.pdf",)

    apple = next(
        part for part in split(client, detail(client, pattern_id)) if part["title"] == "Apple"
    )
    of_apple = request_for(apple["id"])
    assert "Apple sheet" in of_apple.instruction_text
    assert "Pear sheet" not in of_apple.instruction_text
