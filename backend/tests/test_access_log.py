import logging

import pytest

from hoopshelf.access_log import ACCESS_LOGGER_NAME, hide_successful_health_checks


def access_record(path: str, status: int) -> logging.LogRecord:
    return logging.LogRecord(
        ACCESS_LOGGER_NAME,
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:50000", "GET", path, "1.1", status),
        None,
    )


@pytest.fixture
def access_logger():
    logger = logging.getLogger(ACCESS_LOGGER_NAME)
    filters_before = list(logger.filters)
    hide_successful_health_checks()
    yield logger
    logger.filters[:] = filters_before


def test_successful_health_checks_are_not_logged(access_logger):
    assert not access_logger.filter(access_record("/api/health", 200))


def test_failed_health_checks_are_logged(access_logger):
    assert access_logger.filter(access_record("/api/health", 503))


def test_other_requests_are_logged(access_logger):
    assert access_logger.filter(access_record("/api/patterns", 200))
    assert access_logger.filter(access_record("/api/health?verbose=1", 200))


def test_installing_twice_adds_one_filter(access_logger):
    filter_count = len(access_logger.filters)
    hide_successful_health_checks()
    assert len(access_logger.filters) == filter_count
