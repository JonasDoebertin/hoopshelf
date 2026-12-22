import hashlib
from uuid import uuid4

import pytest

from hoopshelf.api import designs as designs_api
from hoopshelf.api import patterns as patterns_api
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import STEP_KEYS, create_job
from hoopshelf.db.patterns import delete_pattern_rows, get_pattern
from hoopshelf.ingest import corrections


@pytest.fixture
def fox(uploaded):
    return uploaded("fox")


@pytest.fixture
def school(uploaded):
    return uploaded("school_alphabet")


@pytest.fixture
def paths(client):
    return client.app.state.paths


def assert_error(response, status_code, code):
    assert response.status_code == status_code, response.json()
    assert response.json()["error"]["code"] == code


def detail_of(client, pattern_id):
    return client.get(f"/api/patterns/{pattern_id}").json()


def design_named(detail, name):
    return next(design for design in detail["designs"] if design["name"] == name)


def file_named(conn, pattern_id, name):
    return conn.execute(
        "SELECT * FROM files WHERE pattern_id = ? AND name = ?", (pattern_id, name)
    ).fetchone()


def search_hits(conn, query):
    return [
        row["rowid"]
        for row in conn.execute(
            "SELECT rowid FROM pattern_search WHERE pattern_search MATCH ?", (query,)
        )
    ]


def original_zip_digest(paths, conn, pattern_id):
    pattern = conn.execute("SELECT * FROM patterns WHERE id = ?", (pattern_id,)).fetchone()
    original = paths.pattern_original_dir(pattern["folder_name"]) / pattern["zip_name"]
    return hashlib.sha256(original.read_bytes()).hexdigest()


def start_job_for(conn, pattern_id):
    with transaction(conn):
        create_job(
            conn,
            job_id=uuid4().hex,
            kind="ingest",
            step_keys=[key for key in STEP_KEYS if key != "ai_suggestions"],
            done_step_keys=("uploading",),
            pattern_id=pattern_id,
        )


def test_moving_answers_with_the_fresh_pattern(client, conn_for_client, paths, school):
    digest = original_zip_digest(paths, conn_for_client, school)
    target = design_named(detail_of(client, school), "Schul_ABC_O")
    file = file_named(conn_for_client, school, "ABC_O.pes")

    response = client.patch(f"/api/files/{file['id']}", json={"design_id": target["id"]})

    assert response.status_code == 200
    body = response.json()
    assert body == detail_of(client, school)
    assert len(body["designs"]) == 26
    assert body["needs_look_count"] == 0
    assert "PES" in design_named(body, "Schul_ABC_O")["formats"]
    assert original_zip_digest(paths, conn_for_client, school) == digest


def test_moving_to_other_files(client, conn_for_client, fox):
    exp = file_named(conn_for_client, fox, "FX_0423_4x4.exp")

    response = client.patch(f"/api/files/{exp['id']}", json={"design_id": None})

    assert response.status_code == 200
    assert [file["id"] for file in response.json()["other_files"]] == [exp["id"]]


def test_deleting_answers_with_the_fresh_pattern(client, conn_for_client, paths, fox):
    digest = original_zip_digest(paths, conn_for_client, fox)
    exp = file_named(conn_for_client, fox, "FX_0423_4x4.exp")

    response = client.delete(f"/api/files/{exp['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body == detail_of(client, fox)
    assert body["file_count"] == 1
    assert client.get(f"/api/files/{exp['id']}/download").status_code == 404
    assert original_zip_digest(paths, conn_for_client, fox) == digest


def test_images_and_instructions_do_not_move(client, conn_for_client, uploaded, school):
    autumn = uploaded("autumn_leaves")
    design_id = detail_of(client, school)["designs"][0]["id"]
    autumn_design_id = detail_of(client, autumn)["designs"][0]["id"]
    photo = file_named(conn_for_client, school, "Schulalphabet_Vorschau.jpg")
    instruction = file_named(conn_for_client, autumn, "Herbst_Anleitung.pdf")

    assert_error(
        client.patch(f"/api/files/{photo['id']}", json={"design_id": design_id}),
        422,
        "file_not_movable",
    )
    assert_error(
        client.patch(f"/api/files/{instruction['id']}", json={"design_id": autumn_design_id}),
        422,
        "file_not_movable",
    )
    assert file_named(conn_for_client, school, "Schulalphabet_Vorschau.jpg")["design_id"] is None


def test_target_in_another_pattern_is_rejected(client, conn_for_client, school, fox):
    fox_design_id = detail_of(client, fox)["designs"][0]["id"]
    file = file_named(conn_for_client, school, "ABC_O.pes")

    response = client.patch(f"/api/files/{file['id']}", json={"design_id": fox_design_id})

    assert_error(response, 422, "design_not_in_pattern")
    assert file_named(conn_for_client, school, "ABC_O.pes")["design_id"] == file["design_id"]


def test_unknown_target_design_is_rejected(client, conn_for_client, fox):
    exp = file_named(conn_for_client, fox, "FX_0423_4x4.exp")

    response = client.patch(f"/api/files/{exp['id']}", json={"design_id": 999})

    assert_error(response, 422, "design_not_in_pattern")


def test_design_id_is_required(client, conn_for_client, fox):
    exp = file_named(conn_for_client, fox, "FX_0423_4x4.exp")

    response = client.patch(f"/api/files/{exp['id']}", json={})

    assert_error(response, 422, "invalid_request")


@pytest.mark.parametrize(
    ("method", "kwargs"),
    [("patch", {"json": {"design_id": None}}), ("delete", {})],
)
def test_unknown_file_is_not_found(client, method, kwargs):
    response = getattr(client, method)("/api/files/999", **kwargs)

    assert_error(response, 404, "file_not_found")


def test_unknown_design_is_not_found(client):
    assert_error(client.patch("/api/designs/999", json={"name": "A"}), 404, "design_not_found")


def test_rename_design(client, conn_for_client, school):
    design_a = design_named(detail_of(client, school), "Schul_ABC_A")

    response = client.patch(f"/api/designs/{design_a['id']}", json={"name": "  Zebra   letter "})

    assert response.status_code == 200
    names = [design["name"] for design in response.json()["designs"]]
    assert names[-1] == "Zebra letter"
    assert response.json() == detail_of(client, school)
    assert search_hits(conn_for_client, '"Zebra letter"') == [school]

    clash = client.patch(f"/api/designs/{design_a['id']}", json={"name": "schul_abc_b"})

    assert_error(clash, 409, "design_name_taken")
    assert design_named(detail_of(client, school), "Zebra letter")["id"] == design_a["id"]


def test_renamed_designs_follow_natural_order(client, school):
    detail = detail_of(client, school)
    design_a = design_named(detail, "Schul_ABC_A")
    design_b = design_named(detail, "Schul_ABC_B")

    client.patch(f"/api/designs/{design_a['id']}", json={"name": "Schul_ABC_Z10"})
    body = client.patch(f"/api/designs/{design_b['id']}", json={"name": "Schul_ABC_Z9"}).json()

    names = [design["name"] for design in body["designs"]]
    assert names[-3:] == ["Schul_ABC_Z", "Schul_ABC_Z9", "Schul_ABC_Z10"]


def test_design_names_clash_without_regard_to_case_beyond_ascii(client, school):
    designs = detail_of(client, school)["designs"]
    client.patch(f"/api/designs/{designs[0]['id']}", json={"name": "Straße"})

    response = client.patch(f"/api/designs/{designs[1]['id']}", json={"name": "STRASSE"})

    assert_error(response, 409, "design_name_taken")


def test_a_design_may_change_the_case_of_its_own_name(client, school):
    design_a = design_named(detail_of(client, school), "Schul_ABC_A")

    response = client.patch(f"/api/designs/{design_a['id']}", json={"name": "SCHUL_ABC_A"})

    assert response.status_code == 200
    assert design_named(response.json(), "SCHUL_ABC_A")["id"] == design_a["id"]


@pytest.mark.parametrize(
    "body", [{"name": "   "}, {"name": "x" * 121}, {"name": None}, {"comment": "x" * 2001}]
)
def test_invalid_design_changes_are_rejected(client, fox, body):
    design_id = detail_of(client, fox)["designs"][0]["id"]

    assert_error(client.patch(f"/api/designs/{design_id}", json=body), 422, "invalid_request")


def test_longest_name_and_comment_are_accepted(client, fox):
    design_id = detail_of(client, fox)["designs"][0]["id"]

    response = client.patch(
        f"/api/designs/{design_id}", json={"name": "x" * 120, "comment": "y" * 2000}
    )

    assert response.status_code == 200
    [design] = response.json()["designs"]
    assert (design["name"], design["comment"]) == ("x" * 120, "y" * 2000)


def test_design_comment_is_searchable(client, conn_for_client, fox):
    design_id = detail_of(client, fox)["designs"][0]["id"]

    response = client.patch(f"/api/designs/{design_id}", json={"comment": "Stitch on fleece"})

    assert response.status_code == 200
    assert response.json()["designs"][0]["comment"] == "Stitch on fleece"
    assert search_hits(conn_for_client, "fleece") == [fox]


def test_decomposed_design_name_and_comment_are_stored_composed(client, fox):
    design_id = detail_of(client, fox)["designs"][0]["id"]

    response = client.patch(
        f"/api/designs/{design_id}",
        json={"name": "Bla\u0308tter", "comment": "Auf Fleece sticken, Ra\u0308nder zuerst"},
    )

    [design] = response.json()["designs"]
    assert (design["name"], design["comment"]) == ("Blätter", "Auf Fleece sticken, Ränder zuerst")


def updated_at_of(conn, pattern_id):
    return conn.execute("SELECT updated_at FROM patterns WHERE id = ?", (pattern_id,)).fetchone()[0]


def test_design_changes_touch_the_pattern(client, conn_for_client, fox):
    design_id = detail_of(client, fox)["designs"][0]["id"]
    before = updated_at_of(conn_for_client, fox)

    client.patch(f"/api/designs/{design_id}", json={"comment": "Soft"})

    assert updated_at_of(conn_for_client, fox) > before


def busy_requests(client, conn, pattern_id):
    design_id = detail_of(client, pattern_id)["designs"][0]["id"]
    file_id = file_named(conn, pattern_id, "FX_0423_4x4.exp")["id"]
    return [
        lambda: client.patch(f"/api/designs/{design_id}", json={"name": "Renamed"}),
        lambda: client.patch(f"/api/files/{file_id}", json={"design_id": None}),
        lambda: client.delete(f"/api/files/{file_id}"),
    ]


@pytest.mark.parametrize("request_index", [0, 1, 2])
def test_corrections_wait_for_an_active_job(client, conn_for_client, fox, request_index):
    send = busy_requests(client, conn_for_client, fox)[request_index]
    start_job_for(conn_for_client, fox)
    before = detail_of(client, fox)

    assert_error(send(), 409, "pattern_busy")
    assert detail_of(client, fox) == before


@pytest.mark.parametrize("request_index", [0, 1, 2])
def test_corrections_wait_for_an_unfinished_pattern(client, conn_for_client, fox, request_index):
    send = busy_requests(client, conn_for_client, fox)[request_index]
    with transaction(conn_for_client):
        conn_for_client.execute("UPDATE patterns SET folder_name = '.job-abc' WHERE id = ?", (fox,))

    assert_error(send(), 409, "pattern_busy")


@pytest.mark.parametrize("request_index", [0, 1, 2])
def test_corrections_name_a_missing_folder(client, conn_for_client, paths, fox, request_index):
    send = busy_requests(client, conn_for_client, fox)[request_index]
    folder_name = get_pattern(conn_for_client, fox)["folder_name"]
    paths.pattern_dir(folder_name).rename(paths.library_dir / "elsewhere")
    before = detail_of(client, fox)

    assert_error(send(), 409, "pattern_folder_missing")
    assert detail_of(client, fox) == before


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("patch", "/api/designs/1", {"json": {"name": "A"}}),
        ("patch", "/api/files/1", {"json": {"design_id": None}}),
        ("delete", "/api/files/1", {}),
    ],
)
def test_corrections_need_the_request_header(bare_client, method, path, kwargs):
    response = getattr(bare_client, method)(path, **kwargs)

    assert response.status_code == 403


def delete_pattern_on_first_call(conn, pattern_id, function):
    """Delete the pattern from another connection, as a second tab would, then go on."""

    def wrapper(*args, **kwargs):
        if get_pattern(conn, pattern_id) is not None:
            with transaction(conn):
                delete_pattern_rows(conn, pattern_id)
        return function(*args, **kwargs)

    return wrapper


@pytest.mark.parametrize("method", ["patch", "delete"])
def test_a_pattern_deleted_while_a_file_correction_draws_is_not_found(
    client, conn_for_client, fox, monkeypatch, method
):
    pes = file_named(conn_for_client, fox, "FX_0423_4x4.pes")
    monkeypatch.setattr(
        corrections,
        "render_stitch_preview",
        delete_pattern_on_first_call(conn_for_client, fox, corrections.render_stitch_preview),
    )
    kwargs = {"json": {"design_id": None}} if method == "patch" else {}

    response = client.request(method.upper(), f"/api/files/{pes['id']}", **kwargs)

    assert_error(response, 404, "pattern_not_found")


@pytest.mark.parametrize(
    ("module", "path", "body"),
    [
        (designs_api, "/api/designs/{design_id}", {"comment": "Gone"}),
        (patterns_api, "/api/patterns/{pattern_id}", {"notes": "Gone"}),
    ],
)
def test_a_pattern_deleted_right_after_a_change_is_not_found(
    client, conn_for_client, fox, monkeypatch, module, path, body
):
    [design] = detail_of(client, fox)["designs"]
    monkeypatch.setattr(
        module,
        "load_settings",
        delete_pattern_on_first_call(conn_for_client, fox, module.load_settings),
    )

    response = client.patch(path.format(design_id=design["id"], pattern_id=fox), json=body)

    assert_error(response, 404, "pattern_not_found")
