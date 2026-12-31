import json
import sqlite3
from collections import defaultdict
from collections.abc import Mapping, Sequence

from hoopshelf.api.errors import ApiError
from hoopshelf.api.schemas import (
    AiSuggestions,
    CategoryRef,
    CoverOut,
    DesignOut,
    DownloadOut,
    DuplicateFile,
    DuplicateMatch,
    ErrorBody,
    FileOut,
    ImageOut,
    InstructionOut,
    JobOut,
    JobResult,
    JobStepOut,
    MotifOut,
    PagePreviewOut,
    PatternDetail,
    PatternMatch,
    PatternSummary,
    PhotoFileOut,
    TitleSuggestion,
    ZipDesignsOut,
    ZipOut,
)
from hoopshelf.db.connection import read_snapshot
from hoopshelf.db.jobs import Job
from hoopshelf.db.patterns import (
    count_other_patterns_with_zip,
    get_pattern,
    list_designs,
    list_files,
    list_images,
    list_zips,
)
from hoopshelf.db.taxonomy import current_category_name
from hoopshelf.ingest.companions import EXP, companions_by_exp
from hoopshelf.ingest.duplicates import find_matching_files
from hoopshelf.ingest.export import companion_archive_names
from hoopshelf.ingest.instructions import instructions_of_pattern
from hoopshelf.ingest.needs_look import Assessment, assess_designs
from hoopshelf.ingest.pattern_files import renamable_file_ids
from hoopshelf.ingest.sets import designs_by_zip, motifs_of, title_of_design
from hoopshelf.naturalsort import natural_sort_key
from hoopshelf.previews.hoops import HOOP_LABELS, hoop_for
from hoopshelf.search.query import SearchMatch
from hoopshelf.settings.formats import sort_formats
from hoopshelf.settings.store import Settings


def image_thumb_url(image_id: int, version: int) -> str:
    return f"/api/images/{image_id}/thumb?v={version}"


def _placeholders(ids: Sequence[int]) -> str:
    return ", ".join("?" for _ in ids)


def present_pattern_summaries(
    conn: sqlite3.Connection,
    pattern_ids: Sequence[int],
    settings: Settings,
    matches: Mapping[int, SearchMatch | None] | None = None,
) -> list[PatternSummary]:
    if not pattern_ids:
        return []
    marks = _placeholders(pattern_ids)
    patterns = {
        row["id"]: row
        for row in conn.execute(
            f"SELECT patterns.*, categories.name AS category_name FROM patterns"
            f" LEFT JOIN categories ON categories.id = patterns.category_id"
            f" WHERE patterns.id IN ({marks})",
            list(pattern_ids),
        )
    }
    tags: dict[int, list[str]] = defaultdict(list)
    for row in conn.execute(
        f"SELECT pattern_tags.pattern_id, tags.name FROM pattern_tags"
        f" JOIN tags ON tags.id = pattern_tags.tag_id WHERE pattern_tags.pattern_id IN ({marks})",
        list(pattern_ids),
    ):
        tags[row["pattern_id"]].append(row["name"])
    design_counts = {
        row["pattern_id"]: row["design_count"]
        for row in conn.execute(
            f"SELECT pattern_id, COUNT(*) AS design_count FROM designs"
            f" WHERE pattern_id IN ({marks}) GROUP BY pattern_id",
            list(pattern_ids),
        )
    }
    formats: dict[int, list[str]] = defaultdict(list)
    for row in conn.execute(
        f"SELECT DISTINCT pattern_id, format FROM files WHERE kind = 'embroidery'"
        f" AND format IS NOT NULL AND pattern_id IN ({marks})",
        list(pattern_ids),
    ):
        formats[row["pattern_id"]].append(row["format"])
    covers = {
        row["pattern_id"]: row
        for row in conn.execute(
            f"SELECT images.pattern_id, images.id, images.kind, images.version FROM patterns"
            f" JOIN images ON images.id = patterns.cover_image_id WHERE patterns.id IN ({marks})",
            list(pattern_ids),
        )
    }
    return [
        _present(
            patterns[pattern_id],
            tags[pattern_id],
            design_counts.get(pattern_id, 0),
            formats[pattern_id],
            covers.get(pattern_id),
            settings,
            _present_match((matches or {}).get(pattern_id)),
        )
        for pattern_id in pattern_ids
    ]


def _present(
    pattern: sqlite3.Row,
    tag_names: list[str],
    design_count: int,
    format_codes: list[str],
    cover: sqlite3.Row | None,
    settings: Settings,
    match: PatternMatch | None,
) -> PatternSummary:
    sorted_formats = sort_formats(format_codes, settings.preferred_format)
    category = (
        CategoryRef(id=pattern["category_id"], name=pattern["category_name"])
        if pattern["category_id"] is not None
        else None
    )
    return PatternSummary(
        id=pattern["id"],
        title=pattern["title"],
        status=pattern["status"],
        category=category,
        tags=sorted(tag_names, key=lambda name: (name.casefold(), name)),
        design_count=design_count,
        cover=(
            CoverOut(
                id=cover["id"],
                kind=cover["kind"],
                thumb_url=image_thumb_url(cover["id"], cover["version"]),
            )
            if cover
            else None
        ),
        formats=sorted_formats,
        preferred_format=settings.preferred_format,
        has_preferred_format=settings.preferred_format in sorted_formats,
        created_at=pattern["created_at"],
        match=match,
    )


def _present_match(match: SearchMatch | None) -> PatternMatch | None:
    return PatternMatch(field=match.field, text=match.text) if match else None


def present_job(job: Job) -> JobOut:
    return JobOut(
        id=job.id,
        kind=job.kind,
        state=job.state,
        filename=job.filename,
        size_bytes=job.size_bytes,
        steps=[
            JobStepOut(key=step.key, state=step.state, detail=step.detail) for step in job.steps
        ],
        pattern_id=job.pattern_id,
        result=(
            JobResult.model_validate(job.result)
            if job.kind == "ingest" and job.result is not None
            else None
        ),
        error=ErrorBody.model_validate(job.error) if job.error is not None else None,
    )


_DOCUMENT_TYPES = {"pdf", "docx", "doc"}


def present_pattern_detail(
    conn: sqlite3.Connection, pattern_id: int, settings: Settings
) -> PatternDetail:
    """The pattern as the editor shows it, read from one state of the database.

    A pattern deleted before the read starts is not found; one deleted during it is still
    described in full. Call it outside a transaction.
    """
    with read_snapshot(conn):
        return _present_pattern_detail(conn, pattern_id, settings)


def _present_pattern_detail(
    conn: sqlite3.Connection, pattern_id: int, settings: Settings
) -> PatternDetail:
    pattern = get_pattern(conn, pattern_id)
    if pattern is None:
        raise ApiError(404, "pattern_not_found")
    summary = present_pattern_summaries(conn, [pattern_id], settings)[0]
    designs = list_designs(conn, pattern_id)
    files = list_files(conn, pattern_id)
    image_rows = list_images(conn, pattern_id)
    files_of_design: dict[int, list[sqlite3.Row]] = defaultdict(list)
    loose_files = []
    for file in files:
        if file["design_id"] is not None:
            files_of_design[file["design_id"]].append(file)
        else:
            loose_files.append(file)

    assessments = assess_designs(
        {
            design["id"]: (
                design["name"],
                [
                    file["format"]
                    for file in files_of_design[design["id"]]
                    if file["kind"] == "embroidery" and file["format"]
                ],
            )
            for design in designs
        }
    )
    stitch_image_of_design = {
        image["design_id"]: image for image in image_rows if image["kind"] == "stitch"
    }
    motifs = motifs_of(designs)
    zips = list_zips(conn, pattern_id)
    archive_names = companion_archive_names(conn, pattern_id)
    instruction_files = instructions_of_pattern(files, designs)
    shown_with_pattern = {file["id"] for file in instruction_files}
    design_outs = [
        _present_design(
            design,
            title_of_design(pattern["title"], design, motifs),
            [file for file in files_of_design[design["id"]] if file["kind"] != "instruction"],
            [
                file
                for file in files_of_design[design["id"]]
                if file["kind"] == "instruction" and file["id"] not in shown_with_pattern
            ],
            archive_names,
            assessments[design["id"]],
            stitch_image_of_design.get(design["id"]),
            settings,
        )
        for design in designs
    ]
    file_by_id = {file["id"]: file for file in files}
    images = [
        (row, _present_image(row, file_by_id.get(row["file_id"]), pattern["cover_image_id"]))
        for row in sorted(image_rows, key=lambda row: _is_added(file_by_id.get(row["file_id"])))
    ]
    other_files = [file for file in loose_files if file["kind"] not in ("image", "instruction")]
    hoops = {
        hoop_for(design["width_mm"], design["height_mm"])
        for design in designs
        if design["width_mm"] is not None and design["height_mm"] is not None
    }
    return PatternDetail(
        **summary.model_dump(),
        notes=pattern["notes"],
        zips=[_present_zip(conn, row) for row in zips],
        file_count=len(files),
        zip_file_count=sum(file["zip_sha256"] is not None for file in files),
        title_suggestion=TitleSuggestion(
            value=pattern["title_suggestion"],
            source=pattern["title_suggestion_source"],
            detail=pattern["title_suggestion_detail"],
        ),
        images=[image for row, image in images if not row["is_hidden"]],
        hidden_photos=[image for row, image in images if row["is_hidden"]],
        designs=design_outs,
        motifs=[
            MotifOut(title=motif.title or pattern["title"], design_ids=list(motif.design_ids))
            for motif in motifs
        ],
        designs_by_zip=[
            ZipDesignsOut(title=entry.title, design_ids=list(entry.design_ids))
            for entry in designs_by_zip(designs, files, zips)
        ],
        asks_to_split=(
            pattern["status"] == "to_review" and not pattern["kept_as_set"] and len(motifs) > 1
        ),
        instructions=[_present_instruction(file, settings) for file in instruction_files],
        other_files=_present_files(other_files, archive_names, settings),
        needs_look_count=sum(design.needs_look for design in design_outs),
        duplicate_matches=_present_duplicate_matches(conn, pattern_id, designs, settings),
        hoop_sizes=[label for label in HOOP_LABELS if label in hoops],
        downloads=_present_downloads(files, settings),
        ai=_present_ai(conn, pattern["ai_state"]),
    )


def _present_ai(conn: sqlite3.Connection, ai_state: str | None) -> AiSuggestions | None:
    """The stored suggestions; a suggested default category goes by its current name."""
    if ai_state is None:
        return None
    suggestions = AiSuggestions.model_validate(json.loads(ai_state))
    if suggestions.category:
        suggestions.category.value = current_category_name(conn, suggestions.category.value)
    return suggestions


def _present_file(
    file: sqlite3.Row,
    settings: Settings,
    companions: Sequence[sqlite3.Row] = (),
    archive_name: str | None = None,
    *,
    can_rename: bool,
) -> FileOut:
    return FileOut(
        id=file["id"],
        name=file["name"],
        format=file["format"],
        kind=file["kind"],
        companion_ids=[companion["id"] for companion in companions],
        archive_name=archive_name,
        size_bytes=file["size_bytes"],
        is_preferred=file["format"] is not None and file["format"] == settings.preferred_format,
        is_added=_is_added(file),
        can_rename=can_rename,
        download_url=_download_url(file),
    )


def _download_url(file: sqlite3.Row) -> str:
    return f"/api/files/{file['id']}/download"


def _present_files(
    files: Sequence[sqlite3.Row], archive_names: Mapping[int, str], settings: Settings
) -> list[FileOut]:
    """The files of one design, or those without one, each EXP followed by its companions."""
    companions_of = companions_by_exp(files)
    renamable_ids = renamable_file_ids(files)
    companion_ids = {file["id"] for companions in companions_of.values() for file in companions}
    return [
        _present_file(
            member,
            settings,
            companions_of.get(member["id"], ()),
            archive_names.get(member["id"]),
            can_rename=member["id"] in renamable_ids,
        )
        for file in files
        if file["id"] not in companion_ids
        for member in (file, *companions_of.get(file["id"], ()))
    ]


def _present_instruction(file: sqlite3.Row, settings: Settings) -> InstructionOut:
    document_type = file["name"].rsplit(".", 1)[-1].lower()
    return InstructionOut(
        **_present_file(file, settings, can_rename=True).model_dump(),
        document_type=document_type if document_type in _DOCUMENT_TYPES else "pdf",
        heading=file["heading"],
        page_count=file["page_count"],
        view_url=f"/api/files/{file['id']}/view" if document_type == "pdf" else None,
        page_preview=_present_page_preview(file),
    )


def _present_page_preview(file: sqlite3.Row) -> PagePreviewOut | None:
    """The version covers the content too, because SQLite can give a new file an old id."""
    if file["page_preview_width_px"] is None:
        return None
    version = f"{file['page_drawing_version']}-{file['sha256'][:12]}"
    return PagePreviewOut(
        url=f"/api/files/{file['id']}/page?v={version}",
        width_px=file["page_preview_width_px"],
        height_px=file["page_preview_height_px"],
    )


def _is_added(file: sqlite3.Row | None) -> bool:
    """Whether someone added the file later instead of it coming in a ZIP."""
    return file is not None and file["zip_sha256"] is None


def _present_image(
    image: sqlite3.Row, file: sqlite3.Row | None, cover_image_id: int | None
) -> ImageOut:
    return ImageOut(
        id=image["id"],
        kind=image["kind"],
        design_id=image["design_id"],
        file_id=image["file_id"],
        thumb_url=image_thumb_url(image["id"], image["version"]),
        full_url=f"/api/images/{image['id']}/full?v={image['version']}",
        is_cover=image["id"] == cover_image_id,
        file=file
        and PhotoFileOut(
            name=file["name"], is_added=_is_added(file), download_url=_download_url(file)
        ),
    )


def _present_zip(conn: sqlite3.Connection, row: sqlite3.Row) -> ZipOut:
    return ZipOut(
        id=row["id"],
        name=row["name"],
        size_bytes=row["size_bytes"],
        other_pattern_count=count_other_patterns_with_zip(conn, row["sha256"], row["pattern_id"]),
        download_url=f"/api/patterns/{row['pattern_id']}/originals/{row['id']}",
    )


def _present_design(
    design: sqlite3.Row,
    pattern_title: str,
    files: list[sqlite3.Row],
    instructions: list[sqlite3.Row],
    archive_names: Mapping[int, str],
    assessment: Assessment,
    stitch_image: sqlite3.Row | None,
    settings: Settings,
) -> DesignOut:
    format_codes = [
        file["format"] for file in files if file["kind"] == "embroidery" and file["format"]
    ]
    format_order = {
        code: position
        for position, code in enumerate(sort_formats(format_codes, settings.preferred_format))
    }
    ordered_files = sorted(
        files,
        key=lambda file: (
            format_order.get(file["format"], len(format_order))
            if file["format"]
            else len(format_order),
            natural_sort_key(file["stored_path"]),
            file["id"],
        ),
    )
    return DesignOut(
        id=design["id"],
        name=design["name"],
        pattern_title=pattern_title,
        comment=design["comment"],
        width_mm=design["width_mm"],
        height_mm=design["height_mm"],
        stitch_count=design["stitch_count"],
        color_count=design["color_count"],
        image_id=stitch_image["id"] if stitch_image else None,
        thumb_url=(
            image_thumb_url(stitch_image["id"], stitch_image["version"]) if stitch_image else None
        ),
        files=_present_files(ordered_files, archive_names, settings),
        instructions=[_present_instruction(file, settings) for file in instructions],
        formats=sort_formats(format_codes, settings.preferred_format),
        missing_formats=sort_formats(assessment.missing_formats, settings.preferred_format),
        duplicate_formats=sort_formats(assessment.duplicate_formats, settings.preferred_format),
        needs_look=assessment.needs_look,
        likely_match_design_id=assessment.likely_match,
    )


def _present_downloads(files: list[sqlite3.Row], settings: Settings) -> list[DownloadOut]:
    """What each archive holds; the one with the EXP files holds their companions too."""
    sizes: dict[str, list[int]] = defaultdict(list)
    for file in files:
        if file["design_id"] is not None and file["kind"] == "embroidery" and file["format"]:
            sizes[file["format"]].append(file["size_bytes"])
    in_designs = [file for file in files if file["design_id"] is not None]
    for companions in companions_by_exp(in_designs).values():
        sizes[EXP].extend(companion["size_bytes"] for companion in companions)
    return [
        DownloadOut(
            format=code,
            file_count=len(sizes[code]),
            total_bytes=sum(sizes[code]),
            is_preferred=code == settings.preferred_format,
        )
        for code in sort_formats(sizes, settings.preferred_format)
    ]


def _present_duplicate_matches(
    conn: sqlite3.Connection,
    pattern_id: int,
    designs: list[sqlite3.Row],
    settings: Settings,
) -> list[DuplicateMatch]:
    matching = find_matching_files(conn, pattern_id)
    if not matching:
        return []
    design_names = {design["id"]: design["name"] for design in designs}
    file_formats = {file["id"]: file["format"] for file in list_files(conn, pattern_id)}
    other_ids = list(dict.fromkeys(match.other_pattern_id for match in matching))
    summaries = {
        summary.id: summary for summary in present_pattern_summaries(conn, other_ids, settings)
    }
    return [
        DuplicateMatch(
            pattern=summaries[other_id],
            files=[
                DuplicateFile(
                    file_id=match.file_id,
                    design_id=match.design_id,
                    design_name=design_names.get(match.design_id),
                    format=file_formats[match.file_id],
                )
                for match in matching
                if match.other_pattern_id == other_id
            ],
        )
        for other_id in other_ids
    ]
