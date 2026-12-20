import pytest

from hoopshelf.db.connection import connect, transaction
from hoopshelf.settings.formats import PREFERRED_FORMAT_CHOICES
from hoopshelf.settings.store import Settings, load_settings
from hoopshelf.settings.store import save_settings as store_settings


def save_settings(conn, changes):
    with transaction(conn):
        return store_settings(conn, changes)


def test_defaults_on_empty_table(conn):
    assert load_settings(conn) == Settings()


def test_saved_setting_survives_a_new_connection(conn, tmp_path):
    save_settings(conn, {"preferred_format": "JEF"})

    other = connect(tmp_path / "test.db")
    try:
        assert load_settings(other).preferred_format == "JEF"
    finally:
        other.close()


def test_save_returns_the_updated_settings(conn):
    saved = save_settings(conn, {"language": "de"})

    assert saved == Settings(language="de")


def test_save_keeps_unchanged_settings(conn):
    save_settings(conn, {"language": "de"})
    save_settings(conn, {"preferred_format": "EXP"})

    assert load_settings(conn) == Settings(language="de", preferred_format="EXP")


def test_extra_params_round_trip(conn):
    params = {"model": "gpt-4.1-mini", "temperature": 0.2}

    save_settings(conn, {"ai_extra_params": params})

    assert load_settings(conn).ai_extra_params == params


def test_password_hash_can_be_removed(conn):
    save_settings(conn, {"password_hash": "scrypt$abc"})
    save_settings(conn, {"password_hash": None})

    assert load_settings(conn).password_hash is None


def test_unknown_key_is_rejected_without_saving(conn):
    with pytest.raises(KeyError):
        save_settings(conn, {"language": "de", "theme": "dark"})

    assert load_settings(conn) == Settings()


def test_unsupported_preferred_format_is_rejected(conn):
    with pytest.raises(ValueError):
        save_settings(conn, {"preferred_format": "ZZZ"})

    assert load_settings(conn).preferred_format == "PES"


def test_preferred_format_choices_follow_the_settings_screen():
    assert [code for code, _ in PREFERRED_FORMAT_CHOICES] == [
        "EXP", "PES", "JEF", "DST", "VP3", "HUS", "XXX", "VIP",
    ]  # fmt: skip


def test_exp_preferred_fixture_sets_the_format(conn, exp_preferred):
    assert load_settings(conn).preferred_format == "EXP"


def test_save_composes_inside_a_caller_transaction(conn):
    with transaction(conn):
        store_settings(conn, {"language": "de"})
        store_settings(conn, {"preferred_format": "EXP"})

    assert load_settings(conn) == Settings(language="de", preferred_format="EXP")


def test_save_is_rolled_back_when_the_surrounding_transaction_fails(conn):
    with pytest.raises(RuntimeError), transaction(conn):
        store_settings(conn, {"language": "de"})
        raise RuntimeError("later step failed")

    assert load_settings(conn) == Settings()
