import hashlib
from functools import partial
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from hoopshelf.config import Config
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import STEP_KEYS, Job, create_job
from hoopshelf.db.migrate import migrate
from hoopshelf.db.patterns import get_pattern, list_zips
from hoopshelf.main import create_app
from hoopshelf.paths import Paths
from hoopshelf.settings.store import save_settings
from tests.ai.fake_service import FakeAiService
from tests.builders.scenarios import SCENARIOS


@pytest.fixture
def config(tmp_path):
    return config_in(tmp_path)


def config_in(folder: Path) -> Config:
    data_dir = folder / "data"
    library_dir = folder / "library"
    data_dir.mkdir()
    library_dir.mkdir()
    return Config(
        data_dir=data_dir,
        library_dir=library_dir,
        frontend_dir=None,
        password=None,
        max_upload_bytes=512 * 1024 * 1024,
    )


@pytest.fixture
def client(config):
    app = create_app(config, start_worker=False)
    with TestClient(app, headers={"X-Hoopshelf-Request": "1"}) as test_client:
        yield test_client


@pytest.fixture
def bare_client(config):
    with TestClient(create_app(config, start_worker=False)) as test_client:
        yield test_client


@pytest.fixture
def paths(config):
    paths = Paths(config)
    paths.ensure_directories()
    return paths


@pytest.fixture
def conn_for_client(client, config):
    connection = connect(config.data_dir / "hoopshelf.db")
    yield connection
    connection.close()


@pytest.fixture
def no_default_categories(conn_for_client):
    """A library whose default categories someone deleted."""
    with transaction(conn_for_client):
        conn_for_client.execute("DELETE FROM categories WHERE default_key IS NOT NULL")


@pytest.fixture
def conn(tmp_path):
    connection = connect(tmp_path / "test.db")
    migrate(connection)
    yield connection
    connection.close()


@pytest.fixture
def exp_preferred(conn):
    with transaction(conn):
        save_settings(conn, {"preferred_format": "EXP"})


def original_zip_of(paths: Paths, conn, pattern_id: int) -> Path:
    """The stored original of a pattern that has a single ZIP."""
    [row] = list_zips(conn, pattern_id)
    folder_name = get_pattern(conn, pattern_id)["folder_name"]
    return paths.pattern_original_dir(folder_name) / row["name"]


def stage_upload(paths: Paths, conn, zip_path: Path, filename: str | None = None) -> Job:
    """Stage a ZIP and its job exactly as a finished upload leaves them.

    The filename defaults to the name of the ZIP file.
    """
    job_id = uuid4().hex
    data = zip_path.read_bytes()
    paths.ensure_directories()
    paths.incoming_zip(job_id).write_bytes(data)
    with transaction(conn):
        return create_job(
            conn,
            job_id=job_id,
            kind="ingest",
            step_keys=[key for key in STEP_KEYS if key != "ai_suggestions"],
            done_step_keys=("uploading",),
            filename=filename or zip_path.name,
            size_bytes=len(data),
            zip_sha256=hashlib.sha256(data).hexdigest(),
        )


@pytest.fixture
def uploaded(client, tmp_path):
    """Upload a scenario through the API, ingest it and return its pattern id."""

    return partial(upload_scenario, client, tmp_path)


def upload_scenario(client: TestClient, folder: Path, scenario: str) -> int:
    (folder / "zips").mkdir(exist_ok=True)
    zip_path = SCENARIOS[scenario](folder / "zips" / f"{scenario}.zip")
    response = client.post(
        "/api/uploads", params={"filename": zip_path.name}, content=zip_path.read_bytes()
    )
    assert response.status_code == 202, response.json()
    client.app.state.worker.run_pending()
    return client.get(f"/api/uploads/{response.json()['job']['id']}").json()["pattern_id"]


@pytest.fixture
def ai_service():
    service = FakeAiService()
    service.start()
    yield service
    service.stop()


@pytest.fixture
def enable_ai(client):
    """Switch AI on through the settings API, pointing at the given endpoint."""

    def enable(endpoint_url: str, **fields) -> None:
        response = client.patch(
            "/api/settings", json={"ai": {"enabled": True, "endpoint_url": endpoint_url, **fields}}
        )
        assert response.status_code == 200, response.json()

    return enable
