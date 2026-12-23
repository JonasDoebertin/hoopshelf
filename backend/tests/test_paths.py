from fastapi.testclient import TestClient

from hoopshelf.main import create_app
from hoopshelf.paths import Paths


def test_database_file_lives_in_data_dir(config):
    assert Paths(config).db_file == config.data_dir / "hoopshelf.db"


def test_previews_dir_lives_in_data_dir(config):
    assert Paths(config).previews_dir == config.data_dir / "previews"


def test_incoming_dir_is_hidden_inside_library(config):
    assert Paths(config).incoming_dir == config.library_dir / ".hoopshelf" / "incoming"


def test_pattern_folders(config):
    paths = Paths(config)
    assert paths.pattern_dir("Fox (3)") == config.library_dir / "Fox (3)"
    assert paths.pattern_files_dir("Fox (3)") == config.library_dir / "Fox (3)" / "files"
    assert paths.pattern_original_dir("Fox (3)") == config.library_dir / "Fox (3)" / "original"


def test_pattern_previews_dir_is_keyed_by_pattern_id(config):
    assert Paths(config).pattern_previews_dir(3) == config.data_dir / "previews" / "3"


def test_image_derivatives_live_in_the_pattern_previews_dir(config):
    paths = Paths(config)
    assert (
        paths.image_derivative(3, 87, "thumb") == paths.previews_dir / "3" / "image-87-thumb.webp"
    )
    assert paths.image_derivative(3, 87, "full") == paths.previews_dir / "3" / "image-87-full.webp"


def test_incoming_job_paths(config):
    paths = Paths(config)
    incoming = config.library_dir / ".hoopshelf" / "incoming"
    assert paths.incoming_part("abc") == incoming / "abc.zip.part"
    assert paths.incoming_zip("abc") == incoming / "abc.zip"
    assert paths.incoming_unpack_dir("abc") == incoming / "abc"


def test_ensure_directories_creates_working_directories_and_is_repeatable(config):
    paths = Paths(config)
    paths.ensure_directories()
    paths.ensure_directories()
    assert paths.previews_dir.is_dir()
    assert paths.incoming_dir.is_dir()


def test_app_lifespan_creates_directories_and_exposes_paths(config):
    with TestClient(create_app(config)) as client:
        paths = client.app.state.paths
        assert paths.previews_dir.is_dir()
        assert paths.incoming_dir.is_dir()


def test_outgoing_dir_is_hidden_inside_library(config):
    assert Paths(config).outgoing_dir == config.library_dir / ".hoopshelf" / "outgoing"
