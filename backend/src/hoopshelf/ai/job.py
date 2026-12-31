import io
import logging
import sqlite3
from pathlib import Path, PurePosixPath

import httpx2
from PIL import Image

from hoopshelf.ai.client import AiConfig, AiError, request_suggestions
from hoopshelf.ai.prompt import (
    MAX_CATEGORIES,
    MAX_IMAGES,
    MAX_TAGS,
    PromptCategory,
    PromptDesign,
    SuggestionRequest,
)
from hoopshelf.ai.suggestions import store_failure, store_suggestion
from hoopshelf.db.connection import read_snapshot, transaction
from hoopshelf.db.default_categories import DEFAULT_CATEGORIES
from hoopshelf.db.jobs import AI_STEP, Job, set_step, will_ask_for_suggestions
from hoopshelf.db.patterns import (
    get_pattern,
    list_designs,
    list_files,
    list_images,
    list_zips,
    path_order_key,
)
from hoopshelf.db.taxonomy import list_categories, suggest_tags
from hoopshelf.ingest.instructions import instructions_of_pattern
from hoopshelf.jobs.worker import JobHandler
from hoopshelf.paths import Paths
from hoopshelf.settings.store import Settings, load_settings

PROMPT_IMAGE_MAX_PX = 768
PROMPT_JPEG_QUALITY = 85
PROMPT_FABRIC_COLOR = (225, 222, 215)
"""Behind the transparent stitch previews, so designs in white thread stay visible."""
MIN_IMAGES_OF_EACH_KIND = 2
INSTRUCTION_SEPARATOR = "\n\n"

logger = logging.getLogger(__name__)


class PatternGone(Exception):
    """The pattern was deleted before its request could be collected."""


def ai_config_from(settings: Settings) -> AiConfig | None:
    if not (settings.ai_enabled and settings.ai_endpoint_url):
        return None
    return AiConfig(
        endpoint_url=settings.ai_endpoint_url,
        api_key=settings.ai_api_key,
        extra_params=settings.ai_extra_params,
    )


def collect_request(
    conn: sqlite3.Connection, paths: Paths, settings: Settings, pattern_id: int
) -> SuggestionRequest:
    """Everything the AI service is told about the pattern and the library.

    The caller reads it inside one `read_snapshot`, so the rows fit together.
    When there are too many categories or tags, the least used ones are left out. After a split,
    what the ZIP holds besides the designs is about the other patterns too, so it is left out.
    So are the instructions of single designs in a set, which hold sizes, colors and the like.
    """
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise PatternGone(pattern_id)
    zips = list_zips(conn, pattern_id)
    shared_origins = {row["sha256"] for row in zips if row["is_partial"]}
    if shared_origins:
        # A split hands the files someone added to every part, like those of the shared ZIP.
        shared_origins.add(None)
    hidden_file_ids = {row["file_id"] for row in list_images(conn, pattern_id) if row["is_hidden"]}
    files = sorted(
        (
            file
            for file in list_files(conn, pattern_id)
            if (file["design_id"] is not None or file["zip_sha256"] not in shared_origins)
            and file["id"] not in hidden_file_ids
        ),
        key=lambda file: path_order_key(file["stored_path"]),
    )
    designs = list_designs(conn, pattern_id)
    instructions = instructions_of_pattern(files, designs)
    instruction_ids = {file["id"] for file in instructions}
    return SuggestionRequest(
        zip_name=", ".join(row["name"] for row in zips if not row["is_partial"]),
        chosen_title=(
            pattern["title"] if pattern["title"] != pattern["title_suggestion"] else None
        ),
        folder_names=_top_level_folders(files),
        designs=tuple(
            PromptDesign(
                name=design["name"],
                width_mm=design["width_mm"],
                height_mm=design["height_mm"],
                stitch_count=design["stitch_count"],
                color_count=design["color_count"],
            )
            for design in designs
        ),
        other_file_names=tuple(
            file["stored_path"]
            for file in files
            if file["id"] in instruction_ids
            or (file["kind"] != "embroidery" and file["design_id"] is None)
        ),
        instruction_text=INSTRUCTION_SEPARATOR.join(
            file["extracted_text"] for file in instructions if file["extracted_text"]
        ),
        categories=_prompt_categories(conn),
        tags=tuple(row["name"] for row in suggest_tags(conn, "", MAX_TAGS)),
        images_jpeg=_prompt_images(conn, paths, pattern_id, files),
        language=settings.language,
    )


def run_suggestion_step(
    conn: sqlite3.Connection,
    paths: Paths,
    settings: Settings,
    job: Job,
    pattern_id: int,
    *,
    transport: httpx2.BaseTransport | None = None,
) -> None:
    """Ask the AI service and store its answer; a failure is recorded, never raised.

    No transaction is open while the service answers, so the library stays writable.
    A step of a job that is no longer running is left as it is.
    """
    try:
        config = ai_config_from(settings)
        if config is None:
            _set_step(conn, job, "skipped")
            return
        _set_step(conn, job, "active")
        with read_snapshot(conn):
            request = collect_request(conn, paths, settings, pattern_id)
        suggestion = request_suggestions(config, request, transport=transport)
        with transaction(conn):
            store_suggestion(conn, pattern_id, suggestion)
            set_step(conn, job.id, AI_STEP, "done")
    except PatternGone:
        return
    except AiError as error:
        _record_failure(conn, job, pattern_id, error.code)
    except Exception:
        logger.exception("Suggestions for pattern %s failed unexpectedly", pattern_id)
        _record_failure(conn, job, pattern_id, "invalid_response")


def make_ai_handler(paths: Paths) -> JobHandler:
    """A job a restart interrupted after its answer was stored does not ask a second time."""

    def handle(conn: sqlite3.Connection, job: Job) -> dict:
        if will_ask_for_suggestions(job):
            run_suggestion_step(conn, paths, load_settings(conn), job, job.pattern_id)
        return {}

    return handle


def _set_step(conn: sqlite3.Connection, job: Job, state: str) -> None:
    with transaction(conn):
        set_step(conn, job.id, AI_STEP, state)


def _record_failure(conn: sqlite3.Connection, job: Job, pattern_id: int, code: str) -> None:
    try:
        with transaction(conn):
            store_failure(conn, pattern_id, code)
            set_step(conn, job.id, AI_STEP, "failed")
    except Exception:
        logger.exception("The failed suggestions for pattern %s could not be recorded", pattern_id)


def _top_level_folders(files: list[sqlite3.Row]) -> tuple[str, ...]:
    paths = (PurePosixPath(file["stored_path"]) for file in files)
    return tuple(dict.fromkeys(path.parts[0] for path in paths if len(path.parts) > 1))


def _prompt_categories(conn: sqlite3.Connection) -> tuple[PromptCategory, ...]:
    """The most used categories: the ones people made, then the defaults in deciding order."""
    by_use = sorted(list_categories(conn), key=lambda row: -row["pattern_count"])[:MAX_CATEGORIES]
    default_order = {key: place for place, key in enumerate(DEFAULT_CATEGORIES)}
    by_use.sort(key=lambda row: default_order.get(row["default_key"], -1))
    return tuple(
        PromptCategory(
            row["name"],
            DEFAULT_CATEGORIES[row["default_key"]].description
            if row["default_key"] in DEFAULT_CATEGORIES
            else None,
        )
        for row in by_use
    )


def _prompt_images(
    conn: sqlite3.Connection, paths: Paths, pattern_id: int, files: list[sqlite3.Row]
) -> tuple[bytes, ...]:
    """Photos in path order and stitch previews in design order, as small JPEGs.

    Two of each go first, so many photos never push out every preview.
    """
    images = list_images(conn, pattern_id)
    stored_path_of_file = {file["id"]: file["stored_path"] for file in files}
    photos = sorted(
        (image for image in images if image["file_id"] in stored_path_of_file),
        key=lambda image: path_order_key(stored_path_of_file[image["file_id"]]),
    )
    stitch_of_design = {image["design_id"]: image for image in images if image["kind"] == "stitch"}
    stitches = [
        stitch_of_design[design["id"]]
        for design in list_designs(conn, pattern_id)
        if design["id"] in stitch_of_design
    ]
    encoded: list[bytes] = []
    reserved = MIN_IMAGES_OF_EACH_KIND
    in_order = [
        *photos[:reserved],
        *stitches[:reserved],
        *photos[reserved:],
        *stitches[reserved:],
    ]
    for image in in_order:
        if len(encoded) == MAX_IMAGES:
            break
        jpeg = _prompt_jpeg(paths.image_derivative(pattern_id, image["id"], "full"))
        if jpeg is not None:
            encoded.append(jpeg)
    return tuple(encoded)


def _prompt_jpeg(source: Path) -> bytes | None:
    try:
        with Image.open(source) as opened:
            opened.load()
            rgba = opened.convert("RGBA")
    except OSError:
        logger.warning("Preview %s could not be read for the AI service", source)
        return None
    flattened = Image.new("RGB", rgba.size, PROMPT_FABRIC_COLOR)
    flattened.paste(rgba, mask=rgba.getchannel("A"))
    flattened.thumbnail((PROMPT_IMAGE_MAX_PX, PROMPT_IMAGE_MAX_PX), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    flattened.save(output, "JPEG", quality=PROMPT_JPEG_QUALITY)
    return output.getvalue()
