import io
import zipfile
from email.message import Message

import pytest


@pytest.fixture
def pattern_id(uploaded):
    return uploaded("bernina")


def detail(client, pattern_id):
    return client.get(f"/api/patterns/{pattern_id}").json()


def design(client, pattern_id, name="Fox"):
    return next(entry for entry in detail(client, pattern_id)["designs"] if entry["name"] == name)


def file_of(design, extension):
    return next(file for file in design["files"] if file["name"].endswith(extension))


def names(files):
    return [file["name"] for file in files]


def download(client, url, **params):
    response = client.get(url, params=params)
    assert response.status_code == 200
    header = Message()
    header["content-disposition"] = response.headers["content-disposition"]
    return header.get_filename(), response


def archive_names(response):
    return zipfile.ZipFile(io.BytesIO(response.content)).namelist()


def test_a_design_lists_companions_right_after_their_exp(client, pattern_id):
    fox = design(client, pattern_id)

    assert names(fox["files"]) == ["Fox.pes", "Fox.exp", "Fox.inf", "Fox.bmp", "Fox.art80"]
    companions = [file_of(fox, extension)["id"] for extension in (".inf", ".bmp")]
    assert file_of(fox, ".exp")["companion_ids"] == companions
    assert file_of(fox, ".pes")["companion_ids"] == []
    assert file_of(fox, ".exp")["archive_name"] == "Fox_EXP.zip"
    assert file_of(fox, ".pes")["archive_name"] is None


def test_companions_are_no_formats_of_their_own(client, pattern_id):
    pattern = detail(client, pattern_id)

    assert pattern["formats"] == ["PES", "EXP", "ART80"]
    owl = design(client, pattern_id, "Owl")
    assert owl["formats"] == ["PES", "EXP"]
    assert owl["missing_formats"] == []
    assert names(pattern["other_files"]) == ["Shop.inf"]


def test_the_exp_download_counts_and_holds_the_companions(client, pattern_id):
    pattern = detail(client, pattern_id)
    exp = next(entry for entry in pattern["downloads"] if entry["format"] == "EXP")
    files = [file for entry in pattern["designs"] for file in entry["files"]]
    sizes = [file["size_bytes"] for file in files if file["format"] in ("EXP", "INF", "BMP")]
    client.patch(f"/api/designs/{design(client, pattern_id)['id']}", json={"name": "Red fox 1.5"})

    _, response = download(client, f"/api/patterns/{pattern_id}/download", format="EXP")

    assert archive_names(response) == [
        "Owl.exp",
        "Owl.inf",
        "Owl.bmp",
        "Red fox 1.5.exp",
        "Red fox 1.5.inf",
        "Red fox 1.5.bmp",
    ]
    assert (exp["file_count"], exp["total_bytes"]) == (6, sum(sizes))


def test_a_single_exp_comes_as_a_zip_with_its_companions(client, pattern_id, paths):
    exp = file_of(design(client, pattern_id), ".exp")

    name, response = download(client, exp["download_url"])

    assert name == "Fox_EXP.zip"
    assert response.headers["content-type"] == "application/zip"
    assert archive_names(response) == ["Fox.exp", "Fox.inf", "Fox.bmp"]
    assert list(paths.outgoing_dir.iterdir()) == []


def test_other_single_files_stay_plain(client, pattern_id):
    fox = design(client, pattern_id)
    for extension in (".pes", ".inf", ".bmp"):
        file = file_of(fox, extension)
        name, response = download(client, file["download_url"])
        assert name == f"Fox{extension}"
        assert len(response.content) == file["size_bytes"]


def test_an_exp_without_companions_stays_a_plain_file(client, uploaded):
    exp = file_of(detail(client, uploaded("fox"))["designs"][0], ".exp")

    name, response = download(client, exp["download_url"])

    assert name.endswith(".exp")
    assert len(response.content) == exp["size_bytes"]


def test_companions_follow_the_number_of_their_exp(client, pattern_id):
    fox, owl = design(client, pattern_id), design(client, pattern_id, "Owl")
    client.patch(f"/api/files/{file_of(owl, '.exp')['id']}", json={"design_id": fox["id"]})

    _, response = download(client, f"/api/patterns/{pattern_id}/download", format="EXP")

    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert archive.namelist() == [
        "Fox.exp",
        "Fox.inf",
        "Fox.bmp",
        "Fox (2).exp",
        "Fox (2).inf",
        "Fox (2).bmp",
    ]
    assert archive.read("Fox.inf") == b"thread colors of Fox"
    assert archive.read("Fox (2).inf") == b"thread colors of Owl"
    moved = client.get(f"/api/files/{file_of(owl, '.exp')['id']}/download")
    assert 'filename="Fox-2_EXP.zip"' in moved.headers["content-disposition"]


def test_a_missing_companion_does_not_hold_back_the_exp(client, pattern_id, paths):
    exp = file_of(design(client, pattern_id), ".exp")
    for path in paths.library_dir.rglob("Fox.inf"):
        path.unlink()

    _, single = download(client, exp["download_url"])
    _, all_files = download(client, f"/api/patterns/{pattern_id}/download", format="EXP")

    assert archive_names(single) == ["Fox.exp", "Fox.bmp"]
    assert "Fox.inf" not in archive_names(all_files)
    inf = file_of(design(client, pattern_id), ".inf")
    assert client.get(inf["download_url"]).status_code == 404


def test_moving_an_exp_out_and_back_takes_its_companions_along(client, pattern_id):
    fox = design(client, pattern_id)
    exp = file_of(fox, ".exp")

    moved_out = client.patch(f"/api/files/{exp['id']}", json={"design_id": None}).json()

    assert names(moved_out["other_files"]) == ["Fox.exp", "Fox.inf", "Fox.bmp", "Shop.inf"]
    assert names(design(client, pattern_id)["files"]) == ["Fox.pes", "Fox.art80"]

    client.patch(f"/api/files/{exp['id']}", json={"design_id": fox["id"]})

    assert names(design(client, pattern_id)["files"]) == names(fox["files"])


def test_a_companion_moves_and_goes_alone(client, pattern_id):
    fox = design(client, pattern_id)

    client.patch(f"/api/files/{file_of(fox, '.inf')['id']}", json={"design_id": None})
    client.delete(f"/api/files/{file_of(fox, '.bmp')['id']}")

    pattern = detail(client, pattern_id)
    assert names(design(client, pattern_id)["files"]) == ["Fox.pes", "Fox.exp", "Fox.art80"]
    assert "Fox.inf" in names(pattern["other_files"])


def test_deleting_an_exp_deletes_its_companions(client, pattern_id, paths):
    exp = file_of(design(client, pattern_id), ".exp")

    pattern = client.delete(f"/api/files/{exp['id']}").json()

    assert names(pattern["other_files"]) == ["Shop.inf"]
    assert names(design(client, pattern_id)["files"]) == ["Fox.pes", "Fox.art80"]
    left = {path.name for path in paths.library_dir.rglob("files/Fox.*")}
    assert left == {"Fox.pes", "Fox.art80"}


def test_a_split_gives_each_design_its_own_companions(client, pattern_id):
    groups = [[entry["id"]] for entry in detail(client, pattern_id)["designs"]]

    result = client.post(f"/api/patterns/{pattern_id}/split", json={"groups": groups}).json()

    for pattern in result["patterns"]:
        part = detail(client, pattern["id"])
        [only] = part["designs"]
        companions = [name for name in names(only["files"]) if name.endswith((".inf", ".bmp"))]
        assert companions == [f"{only['name']}.inf", f"{only['name']}.bmp"]
        assert names(part["other_files"]) == ["Shop.inf"]
