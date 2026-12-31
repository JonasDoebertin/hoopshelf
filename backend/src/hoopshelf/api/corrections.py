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
from hoopshelf.ingest.library import FolderNameTaken
from hoopshelf.ingest.pattern_files import (
    FileNameInvalid,
    FileNameMissing,
    FileNameTaken,
    FileNeedsUpload,
    FileNotRenamable,
    ImageNotFound,
    ImageNotHideable,
    PhotoFormatUnsupported,
    PhotoUnreadable,
)
from hoopshelf.ingest.sets import InvalidSplit

_STATUS_OF_REJECTION: dict[type[CorrectionRejected], int] = {
    PatternNotFound: 404,
    FileNotFound: 404,
    DesignNotFound: 404,
    ImageNotFound: 404,
    PatternBusy: 409,
    PatternFolderMissing: 409,
    DesignNameTaken: 409,
    FileNameTaken: 409,
    PhotoFormatUnsupported: 415,
    FileNeedsUpload: 415,
    PhotoUnreadable: 422,
    FileNameMissing: 422,
    FileNameInvalid: 422,
    FileNotRenamable: 422,
    ImageNotHideable: 422,
    FileNotMovable: 422,
    DesignNotInPattern: 422,
    InvalidSplit: 422,
}


@contextmanager
def rejections_as_api_errors() -> Iterator[None]:
    try:
        yield
    except CorrectionRejected as rejection:
        raise ApiError(_STATUS_OF_REJECTION[type(rejection)], rejection.code) from None
    except FolderNameTaken as taken:
        raise folder_exists(taken) from None


def folder_exists(taken: FolderNameTaken) -> ApiError:
    return ApiError(409, "folder_exists", {"folder_name": taken.folder_name})
