import logging

ACCESS_LOGGER_NAME = "uvicorn.access"
HEALTH_CHECK_PATH = "/api/health"
FIRST_ERROR_STATUS = 400


class HideSuccessfulHealthChecks(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        match record.args:
            case (_, _, str(path), _, int(status), *_):
                return not (path == HEALTH_CHECK_PATH and status < FIRST_ERROR_STATUS)
            case _:
                return True


def hide_successful_health_checks() -> None:
    access_logger = logging.getLogger(ACCESS_LOGGER_NAME)
    if not any(
        isinstance(existing, HideSuccessfulHealthChecks) for existing in access_logger.filters
    ):
        access_logger.addFilter(HideSuccessfulHealthChecks())
