import hashlib
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from hoopshelf.config import Config
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.jobs import STEP_KEYS, Job, create_job, get_job
from hoopshelf.db.migrate import migrate
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.pipeline import make_ingest_handler
from hoopshelf.jobs.worker import Worker
from hoopshelf.main import create_app
from hoopshelf.paths import Paths
from hoopshelf.settings.store import save_settings
from tests.builders.scenarios import SCENARIOS


@pytest.fixture
def config(tmp_path):
    data_dir = tmp_path / "data"
    library_dir = tmp_path / "library"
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
    with TestClient(create_app(config), headers={"X-Hoopshelf-Request": "1"}) as test_client:
        yield test_client


@pytest.fixture
def bare_client(config):
    with TestClient(create_app(config)) as test_client:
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
def conn(tmp_path):
    connection = connect(tmp_path / "test.db")
    migrate(connection)
    yield connection
    connection.close()


@pytest.fixture
def exp_preferred(conn):
    with transaction(conn):
        save_settings(conn, {"preferred_format": "EXP"})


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
def uploaded(client, conn_for_client, paths, tmp_path):
    """Ingest a scenario into the library the `client` serves and return its pattern id."""

    def upload(scenario: str) -> int:
        (tmp_path / "zips").mkdir(exist_ok=True)
        zip_path = SCENARIOS[scenario](tmp_path / "zips" / f"{scenario}.zip")
        job = stage_upload(paths, conn_for_client, zip_path)
        Worker(paths.db_file, {"ingest": make_ingest_handler(paths, IngestLimits())}).run_pending()
        return get_job(conn_for_client, job.id).pattern_id

    return upload
