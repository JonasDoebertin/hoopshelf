import sqlite3
from collections import defaultdict
from collections.abc import Sequence

from hoopshelf.api.schemas import (
    CategoryRef,
    CoverOut,
    ErrorBody,
    JobOut,
    JobResult,
    JobStepOut,
    PatternSummary,
)
from hoopshelf.db.jobs import Job
from hoopshelf.settings.formats import sort_formats
from hoopshelf.settings.store import Settings


def image_thumb_url(image_id: int, version: int) -> str:
    return f"/api/images/{image_id}/thumb?v={version}"


def _placeholders(ids: Sequence[int]) -> str:
    return ", ".join("?" for _ in ids)


def present_pattern_summaries(
    conn: sqlite3.Connection, pattern_ids: Sequence[int], settings: Settings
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
        match=None,
    )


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
        result=JobResult.model_validate(job.result) if job.result is not None else None,
        error=ErrorBody.model_validate(job.error) if job.error is not None else None,
    )
