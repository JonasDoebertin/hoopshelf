import unicodedata
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from hoopshelf.ai.client import ErrorCode
from hoopshelf.db.patterns import DESIGN_COMMENT_MAX_LENGTH, DESIGN_NAME_MAX_LENGTH
from hoopshelf.db.taxonomy import TAG_NAME_MAX_LENGTH, normalize_name
from hoopshelf.settings.formats import PREFERRED_FORMATS

PATTERN_TITLE_MAX_LENGTH = 200
PATTERN_NOTES_MAX_LENGTH = 20_000
CATEGORY_NAME_MAX_LENGTH = 60
FILE_STEM_MAX_LENGTH = 200

PreferredFormatCode = Literal[*PREFERRED_FORMATS]


class SessionOut(BaseModel):
    password_required: bool
    signed_in: bool
    password_source: Literal["env", "settings"] | None
    language: str
    version: str


class PasswordStatus(BaseModel):
    set: bool
    locked_by_env: bool


class AiSettingsOut(BaseModel):
    enabled: bool
    endpoint_url: str | None
    api_key_set: bool
    api_key_last4: str | None
    extra_params: dict[str, Any] | None


class AiConnectionTestOut(BaseModel):
    """`status` is the HTTP status of a refusal (`error_code` `http_error`)."""

    ok: bool
    latency_ms: int | None
    error_code: ErrorCode | None
    status: int | None


class SettingsOut(BaseModel):
    preferred_format: PreferredFormatCode
    preferred_format_choices: list[PreferredFormatCode]
    language: str
    password: PasswordStatus
    update_check_enabled: bool
    ai: AiSettingsOut


class AboutOut(BaseModel):
    version: str
    revision: str | None
    is_release: bool
    maker_name: str
    maker_url: str
    repository_url: str
    release_notes_url: str | None
    license: str
    library_count: int


class UpdateStatusOut(BaseModel):
    state: Literal["up_to_date", "update_available", "not_a_release", "failed", "off"]
    latest_version: str | None
    latest_release_notes_url: str | None
    checked_at: str | None


class LicensedPackageOut(BaseModel):
    id: int
    name: str
    version: str
    license: str


class LicenseGroupOut(BaseModel):
    id: Literal["app", "interface"]
    packages: list[LicensedPackageOut]


class LicenseListOut(BaseModel):
    groups: list[LicenseGroupOut]


class LicenseTextOut(LicensedPackageOut):
    text: str


class LibrarySummary(BaseModel):
    """`pattern_count` and `design_count` cover the saved patterns, as the library shows only those."""

    pattern_count: int
    design_count: int
    to_review_count: int


class CategoryRef(BaseModel):
    id: int
    name: str


class CategoryOut(CategoryRef):
    pattern_count: int


class CategoryList(BaseModel):
    categories: list[CategoryOut]
    missing_defaults: list[str]


class TagOut(BaseModel):
    id: int
    name: str
    pattern_count: int


class TagList(BaseModel):
    tags: list[TagOut]


class CoverOut(BaseModel):
    id: int
    kind: Literal["photo", "stitch"]
    thumb_url: str


class PatternMatch(BaseModel):
    field: str
    text: str


class PatternSummary(BaseModel):
    id: int
    title: str
    status: Literal["to_review", "saved"]
    category: CategoryRef | None
    tags: list[str]
    design_count: int
    cover: CoverOut | None
    formats: list[str]
    preferred_format: str
    has_preferred_format: bool
    created_at: str
    match: PatternMatch | None


class PatternList(BaseModel):
    items: list[PatternSummary]
    total: int


class FileOut(BaseModel):
    id: int
    name: str
    format: str | None
    kind: Literal["embroidery", "image", "instruction", "other"]
    companion_ids: list[int]
    """The files that belong to an EXP: they are downloaded, moved and deleted with it."""
    archive_name: str | None
    """The name of the ZIP an EXP with companions is downloaded as; other files come as they are."""
    size_bytes: int
    is_preferred: bool
    is_added: bool
    """Someone added the file later, so no original ZIP has a copy of it."""
    can_rename: bool
    download_url: str


class PagePreviewOut(BaseModel):
    url: str
    width_px: int
    height_px: int


class InstructionOut(FileOut):
    document_type: Literal["pdf", "docx", "doc"]
    heading: str | None
    page_count: int | None
    view_url: str | None
    page_preview: PagePreviewOut | None


class PhotoFileOut(BaseModel):
    name: str
    is_added: bool
    """Someone added the photo later, so no original ZIP has a copy of it."""
    download_url: str


class ImageOut(BaseModel):
    id: int
    kind: Literal["photo", "stitch"]
    design_id: int | None
    file_id: int | None
    thumb_url: str
    full_url: str
    is_cover: bool
    file: PhotoFileOut | None
    """The file of a photo; a stitch preview has none."""


class DesignOut(BaseModel):
    """`pattern_title` is the title a pattern with this design alone would get."""

    id: int
    name: str
    pattern_title: str
    comment: str
    width_mm: float | None
    height_mm: float | None
    stitch_count: int | None
    color_count: int | None
    image_id: int | None
    thumb_url: str | None
    files: list[FileOut]
    instructions: list[InstructionOut]
    """The ones about this design alone; a pattern with a single design lists them itself."""
    formats: list[str]
    missing_formats: list[str]
    duplicate_formats: list[str]
    needs_look: bool
    likely_match_design_id: int | None


class TitleSuggestion(BaseModel):
    value: str
    source: Literal["pdf_heading", "folder_name", "zip_name", "design_name"]
    detail: str


class MotifOut(BaseModel):
    """The designs that show one picture in several sizes."""

    title: str
    design_ids: list[int]


class ZipDesignsOut(BaseModel):
    """The designs that came in one original ZIP, with the title of the pattern they were."""

    title: str
    design_ids: list[int]


class ZipOut(BaseModel):
    """`other_pattern_count` is the number of other patterns that hold designs of this ZIP."""

    id: int
    name: str
    size_bytes: int
    other_pattern_count: int
    download_url: str


class DownloadOut(BaseModel):
    format: str
    file_count: int
    total_bytes: int
    is_preferred: bool


class DuplicateFile(BaseModel):
    file_id: int
    design_id: int | None
    design_name: str | None
    format: str | None


class DuplicateMatch(BaseModel):
    pattern: PatternSummary
    files: list[DuplicateFile]


SuggestionState = Literal["pending", "accepted", "dismissed"]


class AiSuggestion(BaseModel):
    value: str
    state: SuggestionState


class AiSuggestions(BaseModel):
    status: Literal["ready", "failed"]
    error_code: str | None
    title: AiSuggestion | None
    category: AiSuggestion | None
    tags: list[AiSuggestion]


class PatternDetail(PatternSummary):
    notes: str
    zips: list[ZipOut]
    file_count: int
    zip_file_count: int
    """The files that came in the ZIPs, without those someone added later."""
    title_suggestion: TitleSuggestion
    images: list[ImageOut]
    hidden_photos: list[ImageOut]
    designs: list[DesignOut]
    motifs: list[MotifOut]
    designs_by_zip: list[ZipDesignsOut]
    asks_to_split: bool
    instructions: list[InstructionOut]
    other_files: list[FileOut]
    needs_look_count: int
    duplicate_matches: list[DuplicateMatch]
    hoop_sizes: list[str]
    downloads: list[DownloadOut]
    ai: AiSuggestions | None


def _compose_if_text(value):
    return unicodedata.normalize("NFC", value) if isinstance(value, str) else value


def _compose_and_strip_if_text(value):
    return unicodedata.normalize("NFC", value).strip() if isinstance(value, str) else value


def _normalize_if_text(value):
    return normalize_name(value) if isinstance(value, str) else value


PatternTitle = Annotated[
    str,
    BeforeValidator(_compose_and_strip_if_text),
    StringConstraints(min_length=1, max_length=PATTERN_TITLE_MAX_LENGTH),
]
PatternNotes = Annotated[
    str, BeforeValidator(_compose_if_text), StringConstraints(max_length=PATTERN_NOTES_MAX_LENGTH)
]
TagName = Annotated[
    str, BeforeValidator(_normalize_if_text), StringConstraints(max_length=TAG_NAME_MAX_LENGTH)
]

RequiredTagName = Annotated[TagName, StringConstraints(min_length=1)]

CategoryName = Annotated[
    str,
    BeforeValidator(_normalize_if_text),
    StringConstraints(min_length=1, max_length=CATEGORY_NAME_MAX_LENGTH),
]


class PatternUpdate(BaseModel):
    """The fields to change; a field left out stays as it is. Only `category_id` takes null."""

    model_config = ConfigDict(extra="forbid")

    title: PatternTitle = None
    category_id: int | None = None
    tags: list[TagName] = None
    notes: PatternNotes = None
    cover_image_id: int = None
    status: Literal["saved"] = None
    kept_as_set: Literal[True] = None


SPLIT_MAX_PATTERNS = 1000
MERGE_MAX_PATTERNS = 200


class SplitRequest(BaseModel):
    """Each group of design ids becomes a pattern; designs in no group stay in the set.

    With `named_after` "zips" each group holds the designs of one entry of `designs_by_zip`.
    """

    model_config = ConfigDict(extra="forbid")

    groups: Annotated[
        list[Annotated[list[int], Field(min_length=1)]],
        Field(min_length=1, max_length=SPLIT_MAX_PATTERNS),
    ]
    named_after: Literal["designs", "zips"] = "designs"


class SplitResult(BaseModel):
    """The new patterns in the order of the groups, and the set if it kept some designs."""

    patterns: list[PatternSummary]
    remaining: PatternDetail | None


class MergeRequest(BaseModel):
    """The set gets its category and cover from the main pattern."""

    model_config = ConfigDict(extra="forbid")

    pattern_ids: Annotated[list[int], Field(min_length=2, max_length=MERGE_MAX_PATTERNS)]
    main_pattern_id: int
    title: PatternTitle

    @model_validator(mode="after")
    def _main_is_one_of_different_patterns(self) -> Self:
        if len(set(self.pattern_ids)) != len(self.pattern_ids):
            raise ValueError("A pattern is named twice")
        if self.main_pattern_id not in self.pattern_ids:
            raise ValueError("The main pattern is not one of the merged patterns")
        return self


DesignName = Annotated[
    str,
    BeforeValidator(_normalize_if_text),
    StringConstraints(min_length=1, max_length=DESIGN_NAME_MAX_LENGTH),
]
DesignComment = Annotated[
    str, BeforeValidator(_compose_if_text), StringConstraints(max_length=DESIGN_COMMENT_MAX_LENGTH)
]


class DesignUpdate(BaseModel):
    """The fields to change; a field left out stays as it is."""

    model_config = ConfigDict(extra="forbid")

    name: DesignName = None
    comment: DesignComment = None


class SuggestionUpdate(BaseModel):
    """`accepted` applies the suggestion, `pending` after `accepted` undoes it."""

    model_config = ConfigDict(extra="forbid")

    state: SuggestionState


class TagSuggestionUpdate(BaseModel):
    """The state of one suggested tag, named in the body so any tag survives proxies."""

    model_config = ConfigDict(extra="forbid")

    tag: str
    state: SuggestionState


class TagSuggestionsDismissal(BaseModel):
    """Dismisses every pending tag suggestion; accepted ones stay."""

    model_config = ConfigDict(extra="forbid")

    state: Literal["dismissed"]


class FileUpdate(BaseModel):
    """The design the file moves to; null moves it to "Other files"."""

    model_config = ConfigDict(extra="forbid")

    design_id: int | None


class FileRename(BaseModel):
    """The new name without its extension, which stays as it is."""

    model_config = ConfigDict(extra="forbid")

    stem: Annotated[str, StringConstraints(max_length=FILE_STEM_MAX_LENGTH)]


class ImageUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_hidden: bool


class ErrorBody(BaseModel):
    code: str
    params: dict[str, Any]


StepKey = Literal[
    "uploading",
    "unpacking",
    "reading_designs",
    "checking_duplicates",
    "drawing_previews",
    "ai_suggestions",
]


class JobStepOut(BaseModel):
    key: StepKey
    state: Literal["pending", "active", "done", "skipped", "failed"]
    detail: dict[str, Any]


class JobResult(BaseModel):
    title: str
    design_count: int
    format_count: int
    has_duplicate_files: bool


class JobOut(BaseModel):
    """Only an ingest job has a `result`."""

    id: str
    kind: Literal["ingest", "ai_suggest"]
    state: Literal["queued", "running", "done", "failed"]
    filename: str | None
    size_bytes: int | None
    steps: list[JobStepOut]
    pattern_id: int | None
    result: JobResult | None
    error: ErrorBody | None


class UploadAccepted(BaseModel):
    outcome: Literal["accepted"]
    job: JobOut


class UploadDuplicate(BaseModel):
    outcome: Literal["duplicate_zip"]
    uploaded_at: str
    existing: list[PatternSummary]


class UploadList(BaseModel):
    jobs: list[JobOut]


class ErrorOut(BaseModel):
    error: ErrorBody


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorOut},
    "4XX": {"model": ErrorOut},
    "5XX": {"model": ErrorOut},
}
