from collections.abc import Iterator
from contextlib import contextmanager

from hoopshelf.api.errors import ApiError
from hoopshelf.ingest.corrections import (
    CorrectionRejected,
    DesignNameTaken,
    DesignNotFound,
    DesignNotInPattern,
    FileNotFound,
    FileNotMovable,
    PatternBusy,
    PatternFolderMissing,
    PatternNotFound,
)

_STATUS_OF_REJECTION: dict[type[CorrectionRejected], int] = {
    PatternNotFound: 404,
    FileNotFound: 404,
    DesignNotFound: 404,
    PatternBusy: 409,
    PatternFolderMissing: 409,
    DesignNameTaken: 409,
    FileNotMovable: 422,
    DesignNotInPattern: 422,
}


@contextmanager
def rejections_as_api_errors() -> Iterator[None]:
    try:
        yield
    except CorrectionRejected as rejection:
        raise ApiError(_STATUS_OF_REJECTION[type(rejection)], rejection.code) from None
