import io
import json
import shutil
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import closing, contextmanager
from uuid import uuid4

import httpx2
import pytest
from PIL import Image

from hoopshelf.ai import job as ai_job
from hoopshelf.ai.client import AiConfig
from hoopshelf.ai.job import ai_config_from, collect_request, run_suggestion_step
from hoopshelf.ai.prompt import PromptCategory
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.default_categories import DEFAULT_CATEGORIES
from hoopshelf.db.jobs import STEP_KEYS, claim_next_job, create_job, get_job
from hoopshelf.db.patterns import list_designs, list_images, path_order_key
from hoopshelf.ingest import pipeline
from hoopshelf.settings.store import Settings, save_settings
from tests.ai.fake_service import (
    DEFAULT_SUGGESTION,
    chat_completion,
    closed_port_url,
    mock_transport,
)
from tests.builders.scenarios import SCENARIOS

ENDPOINT = "https://ai.example.test/v1/chat/completions"
AI_SETTINGS = {
    "ai_enabled": True,
    "ai_endpoint_url": ENDPOINT,
    "ai_api_key": "secret-key",
    "ai_extra_params": {"model": "m"},
}


def answer(payload: dict = DEFAULT_SUGGESTION) -> httpx2.MockTransport:
    return mock_transport(lambda request: httpx2.Response(200, json=chat_completion(payload)))


def refuse(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("refused", request=request)


def stored_ai(conn, pattern_id: int) -> dict | None:
    row = conn.execute("SELECT ai_state FROM patterns WHERE id = ?", (pattern_id,)).fetchone()
    return None if row["ai_state"] is None else json.loads(row["ai_state"])


def queue_suggestion_job(conn, pattern_id: int) -> str:
    job_id = uuid4().hex
    with transaction(conn):
        create_job(
            conn,
            job_id=job_id,
            kind="ai_suggest",
            step_keys=("ai_suggestions",),
            pattern_id=pattern_id,
        )
        conn.execute("UPDATE jobs SET state = 'running' WHERE id = ?", (job_id,))
    return job_id


@pytest.fixture
def ai_settings(conn_for_client) -> Settings:
    with transaction(conn_for_client):
        return save_settings(conn_for_client, AI_SETTINGS)


@pytest.fixture
def autumn(uploaded):
    return uploaded("autumn_leaves")


@pytest.fixture
def running_job(conn_for_client, autumn):
    return get_job(conn_for_client, queue_suggestion_job(conn_for_client, autumn))


def upload_zip(client, tmp_path, scenario: str = "autumn_leaves") -> dict:
    zip_path = SCENARIOS[scenario](tmp_path / f"{scenario}.zip")
    response = client.post(
        "/api/uploads", params={"filename": zip_path.name}, content=zip_path.read_bytes()
    )
    assert response.status_code == 202, response.json()
    return response.json()["job"]


@contextmanager
def service_holding_its_answer(client, ai_service) -> Iterator[None]:
    """Run the queued jobs while the AI service keeps its answer back inside the block."""
    ai_service.hold()
    worker = threading.Thread(target=client.app.state.worker.run_pending)
    worker.start()
    assert ai_service.received.wait(10), "the AI service was not asked"
    try:
        yield
    finally:
        ai_service.release()
        worker.join(30)


def run_step(conn, paths, settings, job, pattern_id, transport) -> None:
    run_suggestion_step(conn, paths, settings, job, pattern_id, transport=transport)


def step_states(conn, job_id: str) -> dict[str, str]:
    return {step.key: step.state for step in get_job(conn, job_id).steps}


def suggestion_jobs_of(client, pattern_id: int) -> list[dict]:
    """Every job that asked or will ask the AI service for the pattern, oldest first."""
    with closing(connect(client.app.state.paths.db_file)) as conn:
        rows = conn.execute(
            "SELECT id FROM jobs WHERE kind = 'ai_suggest' AND pattern_id = ?"
            " ORDER BY created_at, rowid",
            (pattern_id,),
        ).fetchall()
    return [client.get(f"/api/uploads/{row['id']}").json() for row in rows]


class TestAiConfigFrom:
    def test_no_configuration_while_ai_is_off(self):
        assert ai_config_from(Settings(ai_endpoint_url=ENDPOINT)) is None

    def test_no_configuration_without_an_endpoint(self):
        assert ai_config_from(Settings(ai_enabled=True)) is None

    def test_configuration_from_the_settings(self):
        settings = Settings(**AI_SETTINGS)

        assert ai_config_from(settings) == AiConfig(ENDPOINT, "secret-key", {"model": "m"})


class TestCollectRequest:
    @pytest.mark.usefixtures("no_default_categories")
    def test_carries_the_pattern_and_the_library(self, client, conn_for_client, paths, autumn):
        client.post("/api/categories", json={"name": "Flowers"})
        client.patch(f"/api/patterns/{autumn}", json={"tags": ["leaf"]})
        settings = Settings(language="de")

        request = collect_request(conn_for_client, paths, settings, autumn)

        assert request.zip_name == "autumn_leaves.zip"
        assert request.chosen_title is None
        assert "HB_eiche_100" in [design.name for design in request.designs]
        assert all(design.stitch_count for design in request.designs)
        assert "Herbst_Anleitung.pdf" in request.other_file_names
        assert not any(name.endswith(".pes") for name in request.other_file_names)
        assert request.other_file_names == tuple(
            sorted(request.other_file_names, key=path_order_key)
        )
        assert "Stickanleitung und Garnfarben" in request.instruction_text
        assert request.categories == (PromptCategory("Flowers"),)
        assert request.tags == ("leaf",)
        assert request.language == "de"

    @pytest.mark.usefixtures("no_default_categories")
    def test_the_most_used_tags_and_categories_come_first(
        self, client, conn_for_client, paths, autumn, uploaded
    ):
        fox = uploaded("fox")
        animals = client.post("/api/categories", json={"name": "Animals"}).json()["id"]
        seasons = client.post("/api/categories", json={"name": "Seasons"}).json()["id"]
        client.post("/api/categories", json={"name": "Aardvarks"})
        client.patch(f"/api/patterns/{autumn}", json={"tags": ["zebra"], "category_id": seasons})
        client.patch(
            f"/api/patterns/{fox}", json={"tags": ["zebra", "apple"], "category_id": seasons}
        )
        client.patch(f"/api/patterns/{autumn}", json={"category_id": animals})

        request = collect_request(conn_for_client, paths, Settings(), autumn)

        assert request.tags == ("zebra", "apple")
        assert [category.name for category in request.categories] == [
            "Animals",
            "Seasons",
            "Aardvarks",
        ]

    def test_default_categories_follow_the_own_ones_in_deciding_order(
        self, client, conn_for_client, paths, autumn
    ):
        client.post("/api/categories", json={"name": "Seasons"})
        categories = client.get("/api/categories").json()["categories"]
        filled = next(category for category in categories if category["name"] == "Filled designs")
        client.patch(f"/api/patterns/{autumn}", json={"category_id": filled["id"]})

        request = collect_request(conn_for_client, paths, Settings(), autumn)

        assert request.categories == (
            PromptCategory("Seasons"),
            *(
                PromptCategory(default.name_in("en"), default.description)
                for default in DEFAULT_CATEGORIES.values()
            ),
        )
        assert request.categories[-1].name == "Filled designs"

    def test_a_title_someone_changed_is_sent(self, client, conn_for_client, paths, autumn):
        client.patch(f"/api/patterns/{autumn}", json={"title": "Autumn leaves"})

        request = collect_request(conn_for_client, paths, Settings(), autumn)

        assert request.chosen_title == "Autumn leaves"

    def test_names_the_folders_of_the_zip(self, conn_for_client, paths, autumn):
        with transaction(conn_for_client):
            conn_for_client.execute(
                "UPDATE files SET stored_path = 'Autumn/' || stored_path"
                " WHERE pattern_id = ? AND kind = 'embroidery'",
                (autumn,),
            )

        request = collect_request(conn_for_client, paths, Settings(), autumn)

        assert request.folder_names == ("Autumn",)

    def test_many_photos_leave_room_for_two_stitch_previews(self, conn_for_client, paths, autumn):
        photo = next(i for i in list_images(conn_for_client, autumn) if i["kind"] == "photo")
        with transaction(conn_for_client):
            for _ in range(5):
                image_id = conn_for_client.execute(
                    "INSERT INTO images (pattern_id, kind, file_id) VALUES (?, 'photo', ?)",
                    (autumn, photo["file_id"]),
                ).lastrowid
                shutil.copy(
                    paths.image_derivative(autumn, photo["id"], "full"),
                    paths.image_derivative(autumn, image_id, "full"),
                )

        request = collect_request(conn_for_client, paths, Settings(), autumn)

        photo_size = (768, 576)
        sizes = [Image.open(io.BytesIO(image)).size for image in request.images_jpeg]
        assert [size == photo_size for size in sizes] == [True, True, False, False]

    def test_takes_the_photo_first_then_stitch_previews_in_design_order(
        self, conn_for_client, paths, autumn
    ):
        request = collect_request(conn_for_client, paths, Settings(), autumn)

        assert len(request.images_jpeg) == 4
        decoded = [Image.open(io.BytesIO(image)) for image in request.images_jpeg]
        assert {image.format for image in decoded} == {"JPEG"}
        assert decoded[0].size == (768, 576)
        assert all(max(image.size) <= 768 for image in decoded)

    def test_stitch_previews_follow_the_design_order(self, conn_for_client, paths, uploaded):
        pattern_id = uploaded("christmas_gnome")
        stitch_images = {
            image["design_id"]: image["id"]
            for image in list_images(conn_for_client, pattern_id)
            if image["kind"] == "stitch"
        }
        designs = list_designs(conn_for_client, pattern_id)
        for index, design in enumerate(designs):
            colour = (255, 0, 0) if index == 0 else (0, 0, 255)
            Image.new("RGB", (40, 20), colour).save(
                paths.image_derivative(pattern_id, stitch_images[design["id"]], "full"), "WEBP"
            )

        request = collect_request(conn_for_client, paths, Settings(), pattern_id)

        first, second = (Image.open(io.BytesIO(image)) for image in request.images_jpeg)
        assert first.getpixel((20, 10))[0] > 200
        assert second.getpixel((20, 10))[2] > 200

    def test_transparency_is_flattened_on_a_fabric_color(self, conn_for_client, paths, uploaded):
        pattern_id = uploaded("fox")
        [image] = list_images(conn_for_client, pattern_id)
        Image.new("RGBA", (2000, 1000), (0, 0, 0, 0)).save(
            paths.image_derivative(pattern_id, image["id"], "full"), "WEBP"
        )

        [jpeg] = collect_request(conn_for_client, paths, Settings(), pattern_id).images_jpeg

        decoded = Image.open(io.BytesIO(jpeg))
        assert decoded.size == (768, 384)
        red, green, blue = decoded.convert("RGB").getpixel((10, 10))
        assert all(200 < channel < 240 for channel in (red, green, blue))

    def test_an_image_missing_on_disk_is_left_out(self, conn_for_client, paths, uploaded):
        pattern_id = uploaded("fox")
        [image] = list_images(conn_for_client, pattern_id)
        paths.image_derivative(pattern_id, image["id"], "full").unlink()

        assert collect_request(conn_for_client, paths, Settings(), pattern_id).images_jpeg == ()


class TestRunSuggestionStep:
    def test_stores_the_suggestion_and_marks_the_step_done(
        self, conn_for_client, paths, ai_settings, running_job, autumn
    ):
        run_step(conn_for_client, paths, ai_settings, running_job, autumn, answer())

        assert step_states(conn_for_client, running_job.id) == {"ai_suggestions": "done"}
        ai = stored_ai(conn_for_client, autumn)
        assert ai["status"] == "ready"
        assert ai["title"]["value"] == "Autumn Leaves Set"

    def test_sends_the_key_and_the_extra_parameters(
        self, conn_for_client, paths, ai_settings, running_job, autumn
    ):
        requests: list[httpx2.Request] = []

        def record(request: httpx2.Request) -> httpx2.Response:
            requests.append(request)
            return httpx2.Response(200, json=chat_completion(DEFAULT_SUGGESTION))

        run_step(conn_for_client, paths, ai_settings, running_job, autumn, mock_transport(record))

        [request] = requests
        assert str(request.url) == ENDPOINT
        assert request.headers["authorization"] == "Bearer secret-key"
        assert json.loads(request.content)["model"] == "m"

    def test_a_failing_service_marks_the_step_failed_and_records_the_code(
        self, conn_for_client, paths, ai_settings, running_job, autumn
    ):
        run_step(conn_for_client, paths, ai_settings, running_job, autumn, mock_transport(refuse))

        assert step_states(conn_for_client, running_job.id) == {"ai_suggestions": "failed"}
        assert get_job(conn_for_client, running_job.id).state == "running"
        assert stored_ai(conn_for_client, autumn) == {
            "status": "failed",
            "error_code": "unreachable",
            "title": None,
            "category": None,
            "tags": [],
        }

    def test_an_unexpected_error_is_logged_and_recorded_as_an_invalid_response(
        self, conn_for_client, paths, ai_settings, running_job, autumn, monkeypatch, caplog
    ):
        def explode(*args, **kwargs):
            raise RuntimeError("boom")

        monkeypatch.setattr(ai_job, "request_suggestions", explode)

        run_step(conn_for_client, paths, ai_settings, running_job, autumn, answer())

        assert step_states(conn_for_client, running_job.id) == {"ai_suggestions": "failed"}
        assert stored_ai(conn_for_client, autumn)["error_code"] == "invalid_response"
        assert "boom" in caplog.text

    def test_without_a_configuration_the_step_is_skipped(
        self, conn_for_client, paths, running_job, autumn
    ):
        run_step(conn_for_client, paths, Settings(), running_job, autumn, answer())

        assert step_states(conn_for_client, running_job.id) == {"ai_suggestions": "skipped"}
        assert stored_ai(conn_for_client, autumn) is None

    @pytest.mark.parametrize("configured", [True, False])
    def test_a_failing_step_update_is_logged_and_never_raised(
        self,
        conn_for_client,
        paths,
        ai_settings,
        running_job,
        autumn,
        monkeypatch,
        caplog,
        configured,
    ):
        def locked(*args, **kwargs):
            raise sqlite3.OperationalError("database is locked")

        monkeypatch.setattr(ai_job, "set_step", locked)
        settings = ai_settings if configured else Settings()

        run_step(conn_for_client, paths, settings, running_job, autumn, answer())

        assert "database is locked" in caplog.text

    def test_a_job_discarded_before_the_step_keeps_no_active_step(
        self, client, conn_for_client, paths, ai_settings, running_job, autumn
    ):
        assert client.delete(f"/api/patterns/{autumn}").status_code == 204

        run_step(conn_for_client, paths, ai_settings, running_job, autumn, answer())

        job = get_job(conn_for_client, running_job.id)
        assert job.state == "failed"
        assert job.error["code"] == "discarded"
        assert "active" not in step_states(conn_for_client, running_job.id).values()

    def test_holds_no_write_lock_while_the_service_answers(
        self, conn_for_client, paths, config, ai_settings, running_job, autumn
    ):
        writes: list[str] = []

        def write_meanwhile(request: httpx2.Request) -> httpx2.Response:
            other = sqlite3.connect(config.data_dir / "hoopshelf.db", timeout=0.1)
            other.execute("BEGIN IMMEDIATE")
            other.execute("UPDATE patterns SET notes = 'edited' WHERE id = ?", (autumn,))
            other.execute("COMMIT")
            other.close()
            writes.append("written")
            return httpx2.Response(200, json=chat_completion(DEFAULT_SUGGESTION))

        run_step(
            conn_for_client,
            paths,
            ai_settings,
            running_job,
            autumn,
            mock_transport(write_meanwhile),
        )

        assert writes == ["written"]
        assert stored_ai(conn_for_client, autumn)["status"] == "ready"
        assert not conn_for_client.in_transaction

    def test_a_pattern_deleted_meanwhile_stays_deleted(
        self, client, conn_for_client, paths, ai_settings, running_job, autumn
    ):
        def delete_meanwhile(request: httpx2.Request) -> httpx2.Response:
            assert client.delete(f"/api/patterns/{autumn}").status_code == 204
            return httpx2.Response(200, json=chat_completion(DEFAULT_SUGGESTION))

        run_step(
            conn_for_client,
            paths,
            ai_settings,
            running_job,
            autumn,
            mock_transport(delete_meanwhile),
        )

        assert client.get(f"/api/patterns/{autumn}").status_code == 404
        assert get_job(conn_for_client, running_job.id).error["code"] == "discarded"


class TestIngestWithAi:
    def upload(self, client, tmp_path, scenario: str = "autumn_leaves") -> dict:
        from tests.builders.scenarios import SCENARIOS

        zip_path = SCENARIOS[scenario](tmp_path / f"{scenario}.zip")
        response = client.post(
            "/api/uploads", params={"filename": zip_path.name}, content=zip_path.read_bytes()
        )
        assert response.status_code == 202, response.json()
        return response.json()["job"]

    def finish(self, client, job: dict) -> dict:
        client.app.state.worker.run_pending()
        return client.get(f"/api/uploads/{job['id']}").json()

    def test_the_upload_lists_the_ai_step_last(self, client, tmp_path, ai_service, enable_ai):
        enable_ai(ai_service.url)

        job = self.upload(client, tmp_path)

        assert [step["key"] for step in job["steps"]] == [
            "uploading",
            "unpacking",
            "reading_designs",
            "checking_duplicates",
            "drawing_previews",
            "ai_suggestions",
        ]

    def test_an_ingest_ends_with_suggestions(self, client, tmp_path, ai_service, enable_ai):
        enable_ai(ai_service.url, extra_params={"model": "vision"})

        job = self.finish(client, self.upload(client, tmp_path))

        assert job["state"] == "done"
        assert job["steps"][-1] == {"key": "ai_suggestions", "state": "done", "detail": {}}
        detail = client.get(f"/api/patterns/{job['pattern_id']}").json()
        assert detail["ai"]["status"] == "ready"
        assert detail["ai"]["title"] == {"value": "Autumn Leaves Set", "state": "pending"}
        [request] = ai_service.requests
        assert request["body"]["model"] == "vision"
        assert len(request["body"]["messages"][1]["content"]) == 5

    def test_the_upload_hands_its_request_to_a_job_of_its_own(
        self, client, tmp_path, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)

        job = self.finish(client, self.upload(client, tmp_path))

        assert job["steps"][-1] == {"key": "ai_suggestions", "state": "done", "detail": {}}
        [suggestion_job] = suggestion_jobs_of(client, job["pattern_id"])
        assert suggestion_job["state"] == "done"
        assert suggestion_job["steps"] == [{"key": "ai_suggestions", "state": "done", "detail": {}}]
        assert len(ai_service.requests) == 1

    def test_an_unreachable_service_leaves_a_complete_pattern(self, client, tmp_path, enable_ai):
        enable_ai(closed_port_url())

        job = self.finish(client, self.upload(client, tmp_path))

        assert job["state"] == "done"
        assert job["result"]["design_count"] == 6
        [suggestion_job] = suggestion_jobs_of(client, job["pattern_id"])
        assert suggestion_job["state"] == "done"
        assert suggestion_job["steps"][0]["state"] == "failed"
        detail = client.get(f"/api/patterns/{job['pattern_id']}").json()
        assert detail["ai"] == {
            "status": "failed",
            "error_code": "unreachable",
            "title": None,
            "category": None,
            "tags": [],
        }
        assert len(detail["designs"]) == 6
        assert len(detail["images"]) == 7
        assert detail["cover"] is not None

    def test_without_ai_the_job_has_five_steps_and_no_suggestions(self, client, tmp_path):
        job = self.finish(client, self.upload(client, tmp_path))

        assert [step["key"] for step in job["steps"]] == [
            "uploading",
            "unpacking",
            "reading_designs",
            "checking_duplicates",
            "drawing_previews",
        ]
        assert job["state"] == "done"
        assert client.get(f"/api/patterns/{job['pattern_id']}").json()["ai"] is None

    def test_ai_switched_off_before_the_job_runs_skips_the_step(
        self, client, tmp_path, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)
        job = self.upload(client, tmp_path)
        client.patch("/api/settings", json={"ai": {"enabled": False}})

        job = self.finish(client, job)

        assert job["state"] == "done"
        assert job["steps"][-1]["state"] == "skipped"
        assert suggestion_jobs_of(client, job["pattern_id"]) == []
        assert ai_service.requests == []

    def test_ai_switched_on_after_the_upload_adds_no_step(
        self, client, tmp_path, ai_service, enable_ai
    ):
        job = self.upload(client, tmp_path)
        enable_ai(ai_service.url)

        job = self.finish(client, job)

        assert job["state"] == "done"
        assert len(job["steps"]) == 5
        assert suggestion_jobs_of(client, job["pattern_id"]) == []
        assert ai_service.requests == []


class TestEditingWhileTheServiceAnswers:
    """Waiting for suggestions does not make the pattern busy."""

    def pattern_of(self, client, job: dict) -> int:
        return client.get(f"/api/uploads/{job['id']}").json()["pattern_id"]

    def test_the_upload_is_done_before_the_service_answers(
        self, client, ai_service, enable_ai, tmp_path
    ):
        enable_ai(ai_service.url)
        job = upload_zip(client, tmp_path, "fox")

        with service_holding_its_answer(client, ai_service):
            finished = client.get(f"/api/uploads/{job['id']}").json()
            active = client.get("/api/uploads").json()["jobs"]

        assert finished["state"] == "done"
        assert finished["result"]["design_count"] == 1
        assert finished["result"]["title"]
        [asking] = active
        assert asking["kind"] == "ai_suggest"
        assert asking["pattern_id"] == finished["pattern_id"]
        assert asking["steps"] == [{"key": "ai_suggestions", "state": "active", "detail": {}}]

    def test_a_title_edit_succeeds_and_drops_the_suggestion_it_equals(
        self, client, ai_service, enable_ai, tmp_path
    ):
        ai_service.suggestion = {"title": "Fox in the forest", "category": "Animals", "tags": []}
        enable_ai(ai_service.url)
        job = upload_zip(client, tmp_path, "fox")

        with service_holding_its_answer(client, ai_service):
            pattern_id = self.pattern_of(client, job)
            response = client.patch(
                f"/api/patterns/{pattern_id}", json={"title": "Fox in the forest"}
            )
            assert response.status_code == 200, response.json()

        assert client.get(f"/api/uploads/{job['id']}").json()["state"] == "done"
        detail = client.get(f"/api/patterns/{pattern_id}").json()
        assert detail["title"] == "Fox in the forest"
        assert detail["ai"]["title"] is None
        assert detail["ai"]["category"] == {"value": "Animals", "state": "pending"}

    def test_saving_and_corrections_succeed(self, client, ai_service, enable_ai, tmp_path):
        enable_ai(ai_service.url)
        job = upload_zip(client, tmp_path, "fox")

        with service_holding_its_answer(client, ai_service):
            pattern_id = self.pattern_of(client, job)
            [design] = client.get(f"/api/patterns/{pattern_id}").json()["designs"]
            renamed = client.patch(f"/api/designs/{design['id']}", json={"name": "Fox"})
            saved = client.patch(f"/api/patterns/{pattern_id}", json={"status": "saved"})
            assert renamed.status_code == 200, renamed.json()
            assert saved.status_code == 200, saved.json()

        detail = client.get(f"/api/patterns/{pattern_id}").json()
        assert detail["status"] == "saved"
        assert detail["ai"]["status"] == "ready"

    def test_accepting_a_title_suggestion_succeeds_while_asking_again(
        self, client, ai_service, enable_ai, uploaded
    ):
        fox = uploaded("fox")
        enable_ai(ai_service.url)
        client.post(f"/api/patterns/{fox}/suggestions")
        client.app.state.worker.run_pending()
        client.post(f"/api/patterns/{fox}/suggestions")

        with service_holding_its_answer(client, ai_service):
            accepted = client.put(
                f"/api/patterns/{fox}/suggestions/title", json={"state": "accepted"}
            )
            assert accepted.status_code == 200, accepted.json()

        detail = client.get(f"/api/patterns/{fox}").json()
        assert detail["title"] == DEFAULT_SUGGESTION["title"]
        assert detail["ai"]["title"] is None

    def test_deleting_the_pattern_discards_the_job(self, client, ai_service, enable_ai, tmp_path):
        enable_ai(ai_service.url)
        job = upload_zip(client, tmp_path, "fox")

        with service_holding_its_answer(client, ai_service):
            pattern_id = self.pattern_of(client, job)
            [asking] = client.get("/api/uploads").json()["jobs"]
            assert client.delete(f"/api/patterns/{pattern_id}").status_code == 204

        job = client.get(f"/api/uploads/{asking['id']}").json()
        assert job["state"] == "failed"
        assert job["error"]["code"] == "discarded"
        assert "active" not in {step["state"] for step in job["steps"]}
        assert client.get(f"/api/patterns/{pattern_id}").status_code == 404


class TestAskAgain:
    @pytest.fixture
    def fox(self, uploaded):
        return uploaded("fox")

    def ask(self, client, pattern_id: int):
        return client.post(f"/api/patterns/{pattern_id}/suggestions")

    def test_queues_a_job_with_the_single_ai_step(self, client, fox, ai_service, enable_ai):
        enable_ai(ai_service.url)

        response = self.ask(client, fox)

        assert response.status_code == 202, response.json()
        job = response.json()
        assert job["kind"] == "ai_suggest"
        assert job["state"] == "queued"
        assert job["pattern_id"] == fox
        assert job["steps"] == [{"key": "ai_suggestions", "state": "pending", "detail": {}}]
        assert job["result"] is None

    def test_the_job_stores_suggestions(self, client, fox, ai_service, enable_ai):
        enable_ai(ai_service.url)
        job_id = self.ask(client, fox).json()["id"]

        client.app.state.worker.run_pending()

        job = client.get(f"/api/uploads/{job_id}").json()
        assert job["state"] == "done"
        assert job["steps"][0]["state"] == "done"
        assert job["result"] is None
        assert client.get(f"/api/patterns/{fox}").json()["ai"]["status"] == "ready"

    def test_a_failing_service_still_ends_the_job_done(self, client, fox, enable_ai):
        enable_ai(closed_port_url())
        job_id = self.ask(client, fox).json()["id"]

        client.app.state.worker.run_pending()

        job = client.get(f"/api/uploads/{job_id}").json()
        assert job["state"] == "done"
        assert job["steps"][0]["state"] == "failed"
        assert client.get(f"/api/patterns/{fox}").json()["ai"]["error_code"] == "unreachable"

    def test_replaces_pending_suggestions_and_keeps_accepted_values(
        self, client, fox, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)
        self.ask(client, fox)
        client.app.state.worker.run_pending()
        accepted = client.put(f"/api/patterns/{fox}/suggestions/title", json={"state": "accepted"})
        assert accepted.status_code == 200, accepted.json()
        ai_service.suggestion = {
            "title": "Autumn Leaves Set",
            "category": "Animals",
            "tags": ["fox"],
        }

        self.ask(client, fox)
        client.app.state.worker.run_pending()

        detail = client.get(f"/api/patterns/{fox}").json()
        assert detail["title"] == "Autumn Leaves Set"
        assert detail["ai"]["title"] is None
        assert detail["ai"]["category"] == {"value": "Animals", "state": "pending"}
        assert detail["ai"]["tags"] == [{"value": "fox", "state": "pending"}]

    def test_asking_twice_while_queued_returns_the_same_job(
        self, client, fox, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)

        first = self.ask(client, fox).json()
        second = self.ask(client, fox)

        assert second.status_code == 202
        assert second.json()["id"] == first["id"]

    def test_an_upload_that_will_still_ask_counts_as_the_request(
        self, client, conn_for_client, fox, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)
        with transaction(conn_for_client):
            drawing = create_job(
                conn_for_client,
                job_id=uuid4().hex,
                kind="ingest",
                step_keys=STEP_KEYS,
                done_step_keys=STEP_KEYS[:4],
                pattern_id=fox,
            )

        response = self.ask(client, fox)

        assert response.status_code == 202
        assert response.json()["id"] == drawing.id

    def test_the_request_an_upload_queued_counts_as_the_request(
        self, client, tmp_path, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)
        ingest = upload_zip(client, tmp_path, "fox")
        with service_holding_its_answer(client, ai_service):
            pattern_id = client.get(f"/api/uploads/{ingest['id']}").json()["pattern_id"]
            [asking] = suggestion_jobs_of(client, pattern_id)
            response = self.ask(client, pattern_id)

        assert response.status_code == 202
        assert response.json()["id"] == asking["id"]
        assert len(ai_service.requests) == 1

    def test_after_the_ingest_a_new_request_is_queued(
        self, client, tmp_path, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)
        ingest = upload_zip(client, tmp_path, "fox")
        client.app.state.worker.run_pending()
        pattern_id = client.get(f"/api/uploads/{ingest['id']}").json()["pattern_id"]

        response = self.ask(client, pattern_id)

        assert response.json()["id"] != ingest["id"]
        assert response.json()["kind"] == "ai_suggest"

    def test_the_request_goes_before_queued_uploads(
        self, client, fox, tmp_path, ai_service, enable_ai
    ):
        enable_ai(ai_service.url)
        upload = upload_zip(client, tmp_path, "christmas_gnome")
        self.ask(client, fox)

        with service_holding_its_answer(client, ai_service):
            assert client.get(f"/api/uploads/{upload['id']}").json()["state"] == "queued"

        assert client.get(f"/api/uploads/{upload['id']}").json()["state"] == "done"

    def test_asking_while_the_upload_runs_puts_its_request_before_queued_uploads(
        self, client, conn_for_client, tmp_path, ai_service, enable_ai, monkeypatch
    ):
        enable_ai(ai_service.url)
        upload_zip(client, tmp_path, "fox")
        waiting = upload_zip(client, tmp_path, "christmas_gnome")
        hand_over = pipeline._IngestRun._hand_over_suggestions
        first_claimed = []

        def ask_then_hand_over(run, pattern_id, result):
            self.ask(client, pattern_id)
            hand_over(run, pattern_id, result)
            with transaction(conn_for_client):
                first_claimed.append(claim_next_job(conn_for_client))

        monkeypatch.setattr(pipeline._IngestRun, "_hand_over_suggestions", ask_then_hand_over)
        client.app.state.worker.run_pending()

        assert first_claimed[0].kind == "ai_suggest"
        assert client.get(f"/api/uploads/{waiting['id']}").json()["state"] == "done"

    def test_without_a_configuration_it_is_refused(self, client, fox):
        response = self.ask(client, fox)

        assert response.status_code == 409
        assert response.json()["error"]["code"] == "ai_not_configured"

    def test_an_unknown_pattern_is_not_found(self, client, ai_service, enable_ai):
        enable_ai(ai_service.url)

        response = self.ask(client, 9999)

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "pattern_not_found"

    def test_needs_the_request_header(self, bare_client, client, fox, ai_service, enable_ai):
        enable_ai(ai_service.url)

        assert bare_client.post(f"/api/patterns/{fox}/suggestions").status_code == 403
