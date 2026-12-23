from pathlib import Path

import pytest

from hoopshelf.config import DEFAULT_MAX_UPLOAD_MB, ConfigError, load_config
from hoopshelf.main import create_default_app


def test_defaults():
    config = load_config({})
    assert config.data_dir == Path("/data")
    assert config.library_dir == Path("/library")
    assert config.frontend_dir is None
    assert config.password is None
    assert config.max_upload_bytes == 512 * 1024 * 1024
    assert config.e2e is False


def test_update_check_url_defaults_to_the_latest_github_release():
    assert load_config({}).update_check_url == (
        "https://api.github.com/repos/JonasDoebertin/hoopshelf/releases/latest"
    )


def test_update_check_url_can_be_replaced():
    config = load_config({"HOOPSHELF_UPDATE_CHECK_URL": "http://127.0.0.1:1/latest"})
    assert config.update_check_url == "http://127.0.0.1:1/latest"


def test_empty_password_means_no_password():
    assert load_config({"HOOPSHELF_PASSWORD": ""}).password is None


def test_end_to_end_mode_needs_the_variable_set_to_one():
    assert load_config({"HOOPSHELF_E2E": "1"}).e2e is True
    assert load_config({"HOOPSHELF_E2E": "0"}).e2e is False


@pytest.mark.parametrize("value", ["0", "-5", "abc", "1.5", "5 MB"])
def test_upload_limit_must_be_a_positive_whole_number(value):
    with pytest.raises(ConfigError, match="HOOPSHELF_MAX_UPLOAD_MB"):
        load_config({"HOOPSHELF_MAX_UPLOAD_MB": value})


def test_upload_limit_is_read_in_megabytes():
    assert load_config({"HOOPSHELF_MAX_UPLOAD_MB": "20"}).max_upload_bytes == 20 * 1024 * 1024


def test_empty_upload_limit_means_the_default():
    config = load_config({"HOOPSHELF_MAX_UPLOAD_MB": ""})
    assert config.max_upload_bytes == DEFAULT_MAX_UPLOAD_MB * 1024 * 1024


def test_default_app_stops_with_a_readable_message_on_invalid_configuration(monkeypatch):
    monkeypatch.setenv("HOOPSHELF_MAX_UPLOAD_MB", "0")
    with pytest.raises(SystemExit) as stop:
        create_default_app()
    assert "HOOPSHELF_MAX_UPLOAD_MB" in str(stop.value.code)
