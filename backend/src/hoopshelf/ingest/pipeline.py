import shutil
import sqlite3
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from PIL import Image

from hoopshelf.ai.job import ai_config_from
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import (
    AI_STEP,
    Job,
    Step,
    attach_pattern,
    ensure_running,
    get_job,
    queue_suggestions,
    set_step,
    store_job_result,
    will_ask_for_suggestions,
)
from hoopshelf.db.patterns import (
    choose_default_cover,
    delete_image,
    delete_images,
    forget_page_previews,
    get_pattern,
    insert_design,
    insert_file,
    insert_image,
    insert_pattern,
    insert_zip,
    list_designs,
    list_files,
    path_order_key,
    set_cover,
    set_folder_name,
    set_preview_source,
    touch_pattern,
)
from hoopshelf.ingest.classify import is_pdf
from hoopshelf.ingest.document_pages import draw_page_preview
from hoopshelf.ingest.documents import DocumentText, read_document
from hoopshelf.ingest.duplicates import MatchingFile, find_matching_files
from hoopshelf.ingest.grouping import DesignGroup, group_designs
from hoopshelf.ingest.library import (
    finalize_pattern_folder,
    is_plain_component,
    pattern_folder_name,
)
from hoopshelf.ingest.limits import IngestLimits
from hoopshelf.ingest.reading import (
    ClassifiedFile,
    classify_unpacked,
    embroidery_files,
    instruction_paths,
    measurement_columns,
    read_design,
    sort_companions,
    sort_instructions,
    suggest_title_from_files,
)
from hoopshelf.ingest.sorting import FILE_SORTING_VERSION
from hoopshelf.ingest.titles import TitleSuggestion
from hoopshelf.ingest.unpack import unpack_zip
from hoopshelf.jobs.worker import JobHandler
from hoopshelf.paths import Paths
from hoopshelf.previews.embroidery import (
    STITCH_DRAWING_VERSION,
    DesignInfo,
    draw_stitch_preview,
    load_pattern,
)
from hoopshelf.previews.images import write_derivatives
from hoopshelf.search.index import reindex_pattern
from hoopshelf.settings.store import load_settings

FALLBACK_ZIP_NAME = "pattern.zip"
MAX_PDF_PAGES_SECONDS = 60


@dataclass(frozen=True)
class _Design:
    group: DesignGroup
    preview_source: PurePosixPath | None
    info: DesignInfo | None


@dataclass(frozen=True)
class _Content:
    files: list[ClassifiedFile]
    designs: list[_Design]
    design_of_file: dict[PurePosixPath, int]
    """The position of the design each companion and instruction belongs to."""
    documents: dict[PurePosixPath, DocumentText | None]
    title: TitleSuggestion


def make_ingest_handler(paths: Paths, limits: IngestLimits) -> JobHandler:
    def handle(conn: sqlite3.Connection, job: Job) -> dict:
        return _IngestRun(paths, limits, conn, job).run()

    return handle


class _IngestRun:
    """Turns a staged upload into a pattern, or finishes one an interrupted run left behind."""

    def __init__(
        self, paths: Paths, limits: IngestLimits, conn: sqlite3.Connection, job: Job
    ) -> None:
        self._paths = paths
        self._limits = limits
        self._conn = conn
        self._job = job
        self._own_cover_id: int | None = None

    def run(self) -> dict:
        """Run the steps still to do; a resumed run keeps the previews it had finished.

        Once the previews are drawn the pattern is hers to edit, so nothing after a restart
        may draw them again or queue a second request to the AI service.
        """
        pattern_id = self._job.pattern_id
        if pattern_id is not None and self._step("drawing_previews").state == "done":
            has_duplicate_files = bool(
                self._step("checking_duplicates").detail.get("matching_file_count")
            )
        else:
            if pattern_id is None:
                pattern_id = self._create_pattern()
            else:
                self._resume(pattern_id)
            has_duplicate_files = bool(self._check_duplicates(pattern_id))
            self._draw_previews(pattern_id)
        result = self._result(pattern_id, has_duplicate_files)
        if will_ask_for_suggestions(self._job):
            self._hand_over_suggestions(pattern_id, result)
        return result

    def _hand_over_suggestions(self, pattern_id: int, result: dict) -> None:
        """Queue the request to the AI service as a job of its own, so the upload ends now.

        The step is done once the job is queued; that job asks the service and shows its
        progress. If a person asked for suggestions while the upload ran, that job goes first.
        Queueing and marking the step happen in one transaction, so a restart can never queue
        a second request.
        """
        with self._writing() as conn:
            store_job_result(conn, self._job.id, result)
            if ai_config_from(load_settings(conn)) is None:
                self._set_step(AI_STEP, "skipped")
                return
            queue_suggestions(
                conn, pattern_id, asked_by_person=get_job(conn, self._job.id).asked_by_person
            )
            self._set_step(AI_STEP, "done")

    def _step(self, key: str) -> Step:
        return next(step for step in self._job.steps if step.key == key)

    @contextmanager
    def _writing(self) -> Iterator[sqlite3.Connection]:
        with transaction(self._conn):
            ensure_running(self._conn, self._job.id)
            yield self._conn

    def _set_step(self, key: str, state: str, detail: dict | None = None) -> None:
        set_step(self._conn, self._job.id, key, state, detail)

    @property
    def _unpack_dir(self) -> Path:
        return self._paths.incoming_unpack_dir(self._job.id)

    @property
    def _uploaded_name(self) -> str:
        return self._job.filename or FALLBACK_ZIP_NAME

    @property
    def _zip_name(self) -> str:
        """The name the original ZIP is stored under."""
        name = self._uploaded_name
        return name if is_plain_component(name) else FALLBACK_ZIP_NAME

    def _create_pattern(self) -> int:
        shutil.rmtree(self._unpack_dir, ignore_errors=True)
        try:
            content = self._read_upload()
            with self._writing():
                pattern_id, folder_name = self._insert_rows(content)
        except Exception:
            self._remove_staged_upload()
            raise
        finalize_pattern_folder(self._paths, self._job.id, folder_name, self._zip_name)
        return pattern_id

    def _remove_staged_upload(self) -> None:
        self._paths.incoming_zip(self._job.id).unlink(missing_ok=True)
        shutil.rmtree(self._unpack_dir, ignore_errors=True)

    def _read_upload(self) -> _Content:
        unpacked = unpack_zip(
            self._paths.incoming_zip(self._job.id),
            self._unpack_dir,
            self._limits,
            checkpoint=lambda: ensure_running(self._conn, self._job.id),
        )
        with self._writing():
            self._set_step("unpacking", "done", {"file_count": len(unpacked.files)})
            self._set_step("reading_designs", "active")
        classified = classify_unpacked(unpacked.files)
        preferred_format = load_settings(self._conn).preferred_format
        groups = group_designs(embroidery_files(classified))
        files, companions = sort_companions(classified, groups)
        instructions = sort_instructions(files, groups)
        designs = [self._read_design(group, preferred_format) for group in groups]
        documents = {
            path: read_document(self._unpack_dir / path) for path in instruction_paths(files)
        }
        title = suggest_title_from_files(
            self._uploaded_name,
            [design.group for design in designs],
            list(documents),
            instructions,
            lambda path: documents[path].heading if documents[path] else None,
        )
        return _Content(
            files=files,
            designs=designs,
            design_of_file=companions | instructions,
            documents=documents,
            title=title,
        )

    def _read_design(self, group: DesignGroup, preferred_format: str) -> _Design:
        reading = read_design(group, self._unpack_dir, preferred_format)
        source = reading.source.stored_path if reading.source else None
        return _Design(group=group, preview_source=source, info=reading.info)

    def _insert_rows(self, content: _Content) -> tuple[int, str]:
        conn = self._conn
        title = content.title
        pattern_id = insert_pattern(
            conn,
            title=title.title,
            folder_name=f".job-{self._job.id}",
            title_suggestion=title.title,
            title_suggestion_source=title.source,
            title_suggestion_detail=title.detail,
            file_sorting_version=FILE_SORTING_VERSION,
        )
        insert_zip(
            conn,
            pattern_id=pattern_id,
            name=self._zip_name,
            size_bytes=self._job.size_bytes,
            sha256=self._job.zip_sha256,
        )
        folder_name = pattern_folder_name(title.title, pattern_id)
        set_folder_name(conn, pattern_id, folder_name)
        design_of_file: dict[PurePosixPath, int] = {}
        design_of_preview_source: dict[PurePosixPath, int] = {}
        design_ids = []
        for design in content.designs:
            design_id = insert_design(
                conn,
                pattern_id=pattern_id,
                name=design.group.name,
                **measurement_columns(design.info),
            )
            design_ids.append(design_id)
            design_of_file.update({file.stored_path: design_id for file in design.group.files})
            if design.preview_source is not None:
                design_of_preview_source[design.preview_source] = design_id
        design_of_file.update(
            {path: design_ids[position] for path, position in content.design_of_file.items()}
        )
        for file in content.files:
            path = file.unpacked.stored_path
            file_id = insert_file(
                conn,
                pattern_id=pattern_id,
                design_id=design_of_file.get(path),
                kind=file.kind,
                file_format=file.format,
                name=path.name,
                original_path=file.unpacked.original_path,
                stored_path=path.as_posix(),
                size_bytes=file.unpacked.size_bytes,
                sha256=file.unpacked.sha256,
                zip_sha256=self._job.zip_sha256,
                **_document_fields(content.documents.get(path)),
            )
            if path in design_of_preview_source:
                set_preview_source(conn, design_of_preview_source[path], file_id)
        reindex_pattern(conn, pattern_id)
        attach_pattern(conn, self._job.id, pattern_id)
        self._set_step(
            "reading_designs",
            "done",
            {
                "design_count": len(content.designs),
                "format_count": _format_count((file.kind, file.format) for file in content.files),
            },
        )
        self._set_step("checking_duplicates", "active")
        return pattern_id, folder_name

    def _resume(self, pattern_id: int) -> None:
        folder_name = get_pattern(self._conn, pattern_id)["folder_name"]
        finalize_pattern_folder(self._paths, self._job.id, folder_name, self._zip_name)
        with self._writing() as conn:
            delete_images(conn, pattern_id)
            forget_page_previews(conn, pattern_id)
        shutil.rmtree(self._paths.pattern_previews_dir(pattern_id), ignore_errors=True)

    def _check_duplicates(self, pattern_id: int) -> list[MatchingFile]:
        matches = find_matching_files(self._conn, pattern_id)
        with self._writing():
            self._set_step(
                "checking_duplicates",
                "done",
                {
                    "matching_file_count": len({match.file_id for match in matches}),
                    "pattern_count": len({match.other_pattern_id for match in matches}),
                },
            )
        return matches

    def _draw_previews(self, pattern_id: int) -> None:
        files_dir = self._paths.pattern_files_dir(
            get_pattern(self._conn, pattern_id)["folder_name"]
        )
        files = list_files(self._conn, pattern_id)
        stored_paths = {file["id"]: file["stored_path"] for file in files}
        designs = list_designs(self._conn, pattern_id)
        total = len(designs)
        with self._writing():
            self._set_step("drawing_previews", "active", {"done": 0, "total": total})
        for done, design in enumerate(designs, start=1):
            source_id = design["preview_source_file_id"]
            if source_id is not None:
                self._add_stitch_image(
                    pattern_id, design["id"], files_dir / stored_paths[source_id]
                )
            with self._writing():
                self._set_step("drawing_previews", "active", {"done": done, "total": total})
        for photo in _in_path_order(file for file in files if file["kind"] == "image"):
            ensure_running(self._conn, self._job.id)
            self._add_image(
                pattern_id, files_dir / photo["stored_path"], kind="photo", file_id=photo["id"]
            )
        self._draw_pdf_pages(files)
        with self._writing() as conn:
            if get_pattern(conn, pattern_id)["cover_image_id"] in (None, self._own_cover_id):
                self._set_default_cover(conn, pattern_id)
            reindex_pattern(conn, pattern_id)
            touch_pattern(conn, pattern_id)
            self._set_step("drawing_previews", "done")

    def _draw_pdf_pages(self, files: Iterable[sqlite3.Row]) -> None:
        """Draw first pages for a limited time; the redrawing after the next start does the rest."""
        deadline = time.monotonic() + MAX_PDF_PAGES_SECONDS
        for file in files:
            if file["kind"] != "instruction" or not is_pdf(file["name"]):
                continue
            if time.monotonic() >= deadline:
                return
            ensure_running(self._conn, self._job.id)
            draw_page_preview(self._conn, self._paths, file["id"])

    def _add_stitch_image(self, pattern_id: int, design_id: int, source: Path) -> None:
        embroidery = load_pattern(source)
        if embroidery is None:
            return
        self._add_image(
            pattern_id, draw_stitch_preview(embroidery), kind="stitch", design_id=design_id
        )

    def _add_image(
        self,
        pattern_id: int,
        source: Path | Image.Image,
        *,
        kind: str,
        file_id: int | None = None,
        design_id: int | None = None,
    ) -> None:
        with self._writing() as conn:
            image_id = insert_image(
                conn,
                pattern_id=pattern_id,
                kind=kind,
                file_id=file_id,
                design_id=design_id,
                drawing_version=STITCH_DRAWING_VERSION,
            )
        written = write_derivatives(
            source,
            self._paths.image_derivative(pattern_id, image_id, "thumb"),
            self._paths.image_derivative(pattern_id, image_id, "full"),
        )
        with self._writing() as conn:
            if not written:
                delete_image(conn, image_id)
            elif get_pattern(conn, pattern_id)["cover_image_id"] is None:
                self._set_default_cover(conn, pattern_id)

    def _set_default_cover(self, conn: sqlite3.Connection, pattern_id: int) -> None:
        """Set the default cover and remember it, so a cover the user picks is never replaced."""
        self._own_cover_id = choose_default_cover(conn, pattern_id)
        set_cover(conn, pattern_id, self._own_cover_id)

    def _result(self, pattern_id: int, has_duplicate_files: bool) -> dict:
        return {
            "title": get_pattern(self._conn, pattern_id)["title"],
            "design_count": len(list_designs(self._conn, pattern_id)),
            "format_count": _format_count(
                (file["kind"], file["format"]) for file in list_files(self._conn, pattern_id)
            ),
            "has_duplicate_files": has_duplicate_files,
        }


def _document_fields(document: DocumentText | None) -> dict:
    if document is None:
        return {}
    return {
        "extracted_text": document.text,
        "heading": document.heading,
        "page_count": document.page_count,
    }


def _format_count(files: Iterable[tuple[str, str | None]]) -> int:
    return len({file_format for kind, file_format in files if kind == "embroidery"})


def _in_path_order(files: Iterable[sqlite3.Row]) -> list[sqlite3.Row]:
    return sorted(files, key=lambda file: path_order_key(file["stored_path"]))
