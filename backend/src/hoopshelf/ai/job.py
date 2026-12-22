import io
import logging
import sqlite3
from pathlib import Path

import httpx2
from PIL import Image

from hoopshelf.ai.client import AiConfig, AiError, request_suggestions
from hoopshelf.ai.prompt import MAX_CATEGORIES, MAX_IMAGES, MAX_TAGS, SuggestionRequest
from hoopshelf.ai.suggestions import store_failure, store_suggestion
from hoopshelf.db.connection import read_snapshot, transaction
from hoopshelf.db.jobs import AI_STEP, Job, set_step, will_ask_for_suggestions
from hoopshelf.db.patterns import get_pattern, list_designs, list_files, list_images, path_order_key
from hoopshelf.db.taxonomy import list_categories, suggest_tags
from hoopshelf.jobs.worker import JobHandler
from hoopshelf.paths import Paths
from hoopshelf.settings.store import Settings, load_settings

PROMPT_IMAGE_MAX_PX = 768
PROMPT_JPEG_QUALITY = 85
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
    Categories and tags come most used first, so the least used ones are left out.
    """
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise PatternGone(pattern_id)
    files = sorted(
        list_files(conn, pattern_id), key=lambda file: path_order_key(file["stored_path"])
    )
    return SuggestionRequest(
        zip_name=pattern["zip_name"],
        current_title=pattern["title"],
        file_names=tuple(file["stored_path"] for file in files),
        instruction_text=INSTRUCTION_SEPARATOR.join(
            file["extracted_text"]
            for file in files
            if file["kind"] == "instruction" and file["extracted_text"]
        ),
        categories=_most_used_categories(conn),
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


def _most_used_categories(conn: sqlite3.Connection) -> tuple[str, ...]:
    by_use = sorted(list_categories(conn), key=lambda row: -row["pattern_count"])
    return tuple(row["name"] for row in by_use[:MAX_CATEGORIES])


def _prompt_images(
    conn: sqlite3.Connection, paths: Paths, pattern_id: int, files: list[sqlite3.Row]
) -> tuple[bytes, ...]:
    """Photos in path order, then stitch previews in design order, as small JPEGs."""
    images = list_images(conn, pattern_id)
    stored_path_of_file = {file["id"]: file["stored_path"] for file in files}
    photos = sorted(
        (image for image in images if image["kind"] == "photo"),
        key=lambda image: path_order_key(stored_path_of_file[image["file_id"]]),
    )
    stitch_of_design = {image["design_id"]: image for image in images if image["kind"] == "stitch"}
    stitches = [
        stitch_of_design[design["id"]]
        for design in list_designs(conn, pattern_id)
        if design["id"] in stitch_of_design
    ]
    encoded: list[bytes] = []
    for image in [*photos, *stitches]:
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
    flattened = Image.new("RGB", rgba.size, "white")
    flattened.paste(rgba, mask=rgba.getchannel("A"))
    flattened.thumbnail((PROMPT_IMAGE_MAX_PX, PROMPT_IMAGE_MAX_PX), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    flattened.save(output, "JPEG", quality=PROMPT_JPEG_QUALITY)
    return output.getvalue()
