import pytest
from fastapi.testclient import TestClient

from hoopshelf.config import Config
from hoopshelf.db.connection import connect, transaction
from hoopshelf.db.migrate import migrate
from hoopshelf.main import create_app
from hoopshelf.settings.store import save_settings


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
