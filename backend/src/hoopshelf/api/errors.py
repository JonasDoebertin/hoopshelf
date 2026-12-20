import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from hoopshelf.api.caching import NO_STORE
from hoopshelf.api.error_shape import error_response
from hoopshelf.api.security import SECURITY_HEADERS

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        params: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.params = params or {}
        self.headers = headers


def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.params, exc.headers)


def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [{"location": list(error["loc"]), "type": error["type"]} for error in exc.errors()]
    return error_response(422, "invalid_request", {"fields": fields})


def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return error_response(
        500, "internal_error", headers={**SECURITY_HEADERS, "Cache-Control": NO_STORE}
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
