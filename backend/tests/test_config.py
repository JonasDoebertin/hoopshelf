from pathlib import Path

from hoopshelf.config import load_config


def test_defaults():
    config = load_config({})
    assert config.data_dir == Path("/data")
    assert config.library_dir == Path("/library")
    assert config.frontend_dir is None
    assert config.password is None
    assert config.max_upload_bytes == 512 * 1024 * 1024
    assert config.e2e is False


def test_empty_password_means_no_password():
    assert load_config({"HOOPSHELF_PASSWORD": ""}).password is None


def test_end_to_end_mode_needs_the_variable_set_to_one():
    assert load_config({"HOOPSHELF_E2E": "1"}).e2e is True
    assert load_config({"HOOPSHELF_E2E": "0"}).e2e is False
