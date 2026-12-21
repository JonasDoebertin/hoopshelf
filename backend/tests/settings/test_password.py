from dataclasses import replace

import pytest

from hoopshelf.settings.password import (
    check_password,
    fingerprint_matches,
    hash_password,
    password_fingerprint,
    password_source,
    verify_password,
)
from hoopshelf.settings.store import Settings


@pytest.fixture
def no_password(config):
    return config


@pytest.fixture
def env_password(config):
    return replace(config, password="hoop")


def test_hash_matches_its_password():
    assert verify_password("hoop", hash_password("hoop"))


def test_hash_does_not_match_another_password():
    assert not verify_password("loop", hash_password("hoop"))


def test_two_hashes_of_one_password_differ():
    assert hash_password("hoop") != hash_password("hoop")


def test_hash_names_its_parameters():
    algorithm, log2_n, r, p, salt, key = hash_password("hoop").split("$")

    assert (algorithm, log2_n, r, p) == ("scrypt", "15", "8", "1")
    assert salt and key


@pytest.mark.parametrize(
    "stored",
    [
        "",
        "hoop",
        "scrypt$15$8$1$salt",
        "bcrypt$15$8$1$c2FsdA==$a2V5",
        "scrypt$x$8$1$c2FsdA==$a2V5",
        "scrypt$15$8$1$not base64!$a2V5",
        "scrypt$40$8$1$c2FsdA==$a2V5",
        "scrypt$15$8$1$c2FsdA==$a2V5",
    ],
)
def test_malformed_stored_value_matches_nothing(stored):
    assert not verify_password("hoop", stored)


def test_no_password_has_no_source(no_password):
    assert password_source(no_password, Settings()) is None


def test_stored_password_comes_from_the_settings(no_password):
    settings = Settings(password_hash=hash_password("hoop"))

    assert password_source(no_password, settings) == "settings"


def test_environment_password_wins_over_the_stored_one(env_password):
    settings = Settings(password_hash=hash_password("other"))

    assert password_source(env_password, settings) == "env"
    assert check_password(env_password, settings, "hoop")
    assert not check_password(env_password, settings, "other")


def test_stored_password_is_checked_against_its_hash(no_password):
    settings = Settings(password_hash=hash_password("hoop"))

    assert check_password(no_password, settings, "hoop")
    assert not check_password(no_password, settings, "Hoop")


def test_nothing_passes_without_a_password(no_password):
    assert not check_password(no_password, Settings(), "")


def test_fingerprint_follows_the_environment_password(env_password):
    settings = Settings()
    fingerprint = password_fingerprint(env_password, settings)

    assert fingerprint_matches(env_password, settings, fingerprint)
    assert not fingerprint_matches(replace(env_password, password="loop"), settings, fingerprint)
    assert not fingerprint_matches(replace(env_password, password=None), settings, fingerprint)
    assert "hoop" not in fingerprint


def test_environment_fingerprint_has_its_own_salt(env_password):
    first = password_fingerprint(env_password, Settings())
    second = password_fingerprint(env_password, Settings())

    assert first != second
    assert first.split(":")[1] != second.split(":")[1]
    assert fingerprint_matches(env_password, Settings(), second)


@pytest.mark.parametrize(
    "stored",
    [None, 42, "", "none", "env:abc", "env:not base64!:a2V5", "env::a2V5", "env:c2FsdA==:a2V5"],
)
def test_malformed_or_old_fingerprint_does_not_match(env_password, stored):
    assert not fingerprint_matches(env_password, Settings(), stored)


def test_fingerprint_follows_the_stored_password(no_password):
    first = Settings(password_hash=hash_password("hoop"))
    second = Settings(password_hash=hash_password("hoop"))
    fingerprint = password_fingerprint(no_password, first)

    assert fingerprint_matches(no_password, first, fingerprint)
    assert not fingerprint_matches(no_password, second, fingerprint)
    assert not fingerprint_matches(no_password, Settings(), fingerprint)
    assert fingerprint_matches(
        no_password, Settings(), password_fingerprint(no_password, Settings())
    )
