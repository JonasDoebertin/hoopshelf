"""Splitting a pattern into several and merging several patterns into one set.

Both write new patterns and replace the old ones. The folders are written before the rows,
because linking or copying files must not hold SQLite's write lock:

1. A short transaction reads the patterns, reserves the ids of the new ones and records a
   tombstone for each new folder.
2. The new folders are written. Files are hard links where the file system allows it, so a ZIP
   that several patterns share takes its space once, and every folder stays complete by itself.
3. A second transaction checks that nothing changed meanwhile, writes the rows, links the
   previews, takes the tombstones back and deletes what was replaced.
4. The replaced folders and files are removed.

A process that stops before the second commit leaves the old patterns as they were, and the next
start removes the tombstoned folders. One that stops after it leaves the new patterns complete.
"""

import json
import logging
import os
import shutil
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from hoopshelf.ai.job import ai_config_from
from hoopshelf.db.connection import transaction
from hoopshelf.db.jobs import queue_suggestions
from hoopshelf.db.patterns import (
    DESIGN_NAME_MAX_LENGTH,
    add_folder_tombstone,
    choose_default_cover,
    copy_row,
    count_patterns_with_zip,
    delete_design,
    delete_file_row,
    get_pattern,
    insert_pattern,
    list_designs,
    list_files,
    list_images,
    list_zips,
    mark_zip_partial,
    remove_folder_tombstone,
    reserve_pattern_ids,
    set_cover,
    set_preview_source,
    update_pattern,
)
from hoopshelf.db.taxonomy import list_pattern_tag_names, set_pattern_tags
from hoopshelf.ingest.corrections import (
    DERIVATIVE_SIZES,
    CorrectionRejected,
    PatternBusy,
    ensure_pattern_idle,
    finish_correction,
    image_ids_of,
    keep_a_cover,
    remove_derivatives,
    remove_stored_file,
)
from hoopshelf.ingest.deletion import (
    DeletedPattern,
    delete_from_disk,
    delete_rows,
    forget_tombstone,
)
from hoopshelf.ingest.export import unique_file_names
from hoopshelf.ingest.foldernames import FolderNames
from hoopshelf.ingest.library import FolderNameTaken, delete_pattern_folder, pattern_folder_name
from hoopshelf.ingest.motifs import Motif, SizedDesign, find_motifs
from hoopshelf.ingest.titles import clean_design_name, clean_zip_name
from hoopshelf.paths import Paths
from hoopshelf.settings.store import load_settings

TITLE_MAX_LENGTH = 200
NOTES_SEPARATOR = "\n\n"

logger = logging.getLogger(__name__)


class InvalidSplit(CorrectionRejected):
    """The groups name a design twice or one the set does not have, or move the whole set."""

    code = "invalid_split"


def motifs_of(designs: Sequence[sqlite3.Row]) -> list[Motif]:
    return find_motifs(
        [SizedDesign(row["id"], row["name"], row["width_mm"], row["height_mm"]) for row in designs]
    )


def title_of_design(set_title: str, design: sqlite3.Row, motifs: Sequence[Motif]) -> str:
    """The title of a pattern with this design alone; one named after its size needs the set's."""
    motif = next(motif for motif in motifs if design["id"] in motif.design_ids)
    title = clean_design_name(design["name"])
    return title if motif.title else f"{set_title} {title}"[:TITLE_MAX_LENGTH]


@dataclass(frozen=True)
class DesignsOfZip:
    zip: sqlite3.Row
    title: str
    """The title of the pattern the ZIP belonged to before a merge, else the name of the ZIP."""
    design_ids: tuple[int, ...]


def designs_by_zip(
    designs: Sequence[sqlite3.Row], files: Sequence[sqlite3.Row], zips: Sequence[sqlite3.Row]
) -> list[DesignsOfZip]:
    """Every design with the ZIP most of its files came in; empty when one came in none of them.

    A file can move to a design of another ZIP, so a design may hold files of several.
    """
    origins: dict[int, Counter[str]] = defaultdict(Counter)
    for file in files:
        if file["design_id"] is not None and file["zip_sha256"] is not None:
            origins[file["design_id"]][file["zip_sha256"]] += 1
    members: dict[str, list[int]] = {row["sha256"]: [] for row in zips}
    for design in designs:
        [(checksum, _)] = origins[design["id"]].most_common(1) or [(None, 0)]
        if checksum not in members:
            return []
        members[checksum].append(design["id"])
    return [
        DesignsOfZip(
            zip=row,
            title=row["title"] or clean_zip_name(row["name"])[:TITLE_MAX_LENGTH].rstrip(),
            design_ids=tuple(members[row["sha256"]]),
        )
        for row in zips
        if members[row["sha256"]]
    ]


def split_pattern(
    conn: sqlite3.Connection,
    paths: Paths,
    pattern_id: int,
    groups: Sequence[Sequence[int]],
    *,
    named_after_zips: bool = False,
) -> list[int]:
    """Turn each group of designs into a pattern of its own, in the order of the groups.

    When the groups hold every design, the new patterns replace the set. Otherwise the set
    keeps the designs no group names. A new pattern is named after its designs, or after its
    original ZIP; then each group has to hold the designs of one ZIP. The AI service, if there
    is one, is asked about each new pattern.
    """

    def plan(sources: list[_Source]) -> list[_NewPattern]:
        [source] = sources
        _check_groups(source, groups)
        # The library lists the highest id of the same moment first.
        ids = reversed(reserve_pattern_ids(conn, len(groups)))
        created_at = _now()
        asks_ai = ai_config_from(load_settings(conn)) is not None
        titles = _titles_after_zips if named_after_zips else _titles_after_designs
        return [
            _part_of_set(source, set(group), title, new_id, created_at, asks_ai=asks_ai)
            for group, title, new_id in zip(groups, titles(source, groups), ids, strict=True)
        ]

    taken = {design_id for group in groups for design_id in group}
    return _replace(conn, paths, [pattern_id], plan, taken_design_ids=taken)


def merge_patterns(
    conn: sqlite3.Connection,
    paths: Paths,
    pattern_ids: Sequence[int],
    *,
    main_pattern_id: int,
    title: str,
) -> int:
    """Combine the patterns into one saved set with the category and cover of the main one."""

    def plan(sources: list[_Source]) -> list[_NewPattern]:
        [new_id] = reserve_pattern_ids(conn, 1)
        return [_merged_set(sources, new_id, title, _zips_still_split(conn, sources))]

    in_order = [main_pattern_id, *(other for other in pattern_ids if other != main_pattern_id)]
    [merged_id] = _replace(conn, paths, in_order, plan)
    return merged_id


@dataclass(frozen=True)
class _Source:
    """A pattern as it is read; two of them are equal when nothing changed in between."""

    pattern: sqlite3.Row
    designs: tuple[sqlite3.Row, ...]
    files: tuple[sqlite3.Row, ...]
    images: tuple[sqlite3.Row, ...]
    zips: tuple[sqlite3.Row, ...]
    tags: tuple[str, ...]


@dataclass(frozen=True)
class _PlacedFile:
    """A file or ZIP of a source pattern and its name in the new folder."""

    row: sqlite3.Row
    source_folder: str
    name: str


@dataclass(frozen=True)
class _PlacedZip(_PlacedFile):
    title: str | None
    is_partial: bool


@dataclass(frozen=True)
class _PartTitle:
    """The title of a new pattern and what the app would have suggested for it."""

    title: str
    suggestion: str
    source: str
    detail: str


@dataclass(frozen=True)
class _NewPattern:
    id: int
    title: str
    title_suggestion: str
    title_suggestion_source: str
    title_suggestion_detail: str
    status: str
    category_id: int | None
    notes: str
    tags: tuple[str, ...]
    ai_state: str | None
    asks_ai: bool
    created_at: str
    designs: tuple[tuple[sqlite3.Row, str], ...]
    """The rows to copy, each with its name in the new pattern."""
    files: tuple[_PlacedFile, ...]
    zips: tuple[_PlacedZip, ...]
    images: tuple[sqlite3.Row, ...]
    cover_image_id: int | None
    """The image of a source pattern whose copy becomes the cover."""
    file_sorting_version: int

    @property
    def folder_name(self) -> str:
        return pattern_folder_name(self.title, self.id)


def _replace(
    conn: sqlite3.Connection,
    paths: Paths,
    pattern_ids: Sequence[int],
    plan: Callable[[list[_Source]], list[_NewPattern]],
    *,
    taken_design_ids: set[int] | None = None,
) -> list[int]:
    with transaction(conn):
        sources = [_read_source(conn, paths, pattern_id) for pattern_id in pattern_ids]
        new_patterns = plan(sources)
        for new in new_patterns:
            if paths.pattern_dir(new.folder_name).exists():
                raise FolderNameTaken(new.folder_name)
            add_folder_tombstone(conn, new.folder_name)
    leftovers = _Leftovers()
    try:
        for new in new_patterns:
            _write_folder(paths, new)
        with transaction(conn):
            if [_read_source(conn, paths, pattern_id) for pattern_id in pattern_ids] != sources:
                raise PatternBusy(pattern_ids)
            for new in new_patterns:
                _insert(conn, paths, new)
                remove_folder_tombstone(conn, new.folder_name)
            for source in sources:
                remaining = [
                    design
                    for design in source.designs
                    if taken_design_ids is not None and design["id"] not in taken_design_ids
                ]
                if remaining:
                    leftovers.take_out(conn, source, taken_design_ids)
                else:
                    leftovers.deleted.append(delete_rows(conn, source.pattern))
    except BaseException:
        _discard(conn, paths, new_patterns)
        raise
    leftovers.remove(conn, paths)
    return [new.id for new in new_patterns]


class _Leftovers:
    """What the replaced patterns leave on disk once their rows are gone."""

    def __init__(self) -> None:
        self.deleted: list[DeletedPattern] = []
        self._files: list[tuple[str, str]] = []
        self._images: dict[int, set[int]] = {}

    def take_out(self, conn: sqlite3.Connection, source: _Source, design_ids: set[int]) -> None:
        pattern_id = source.pattern["id"]
        images_before = image_ids_of(conn, pattern_id)
        for file in source.files:
            if file["design_id"] in design_ids:
                delete_file_row(conn, file["id"])
                self._files.append((source.pattern["folder_name"], file["stored_path"]))
        for zip_row in source.zips:
            if zip_row["sha256"] in _zips_of_designs(source, design_ids):
                mark_zip_partial(conn, zip_row["id"])
        for design_id in design_ids:
            delete_design(conn, design_id)
        update_pattern(conn, pattern_id, {"kept_as_set": 1})
        keep_a_cover(conn, pattern_id)
        finish_correction(conn, pattern_id)
        self._images[pattern_id] = images_before - image_ids_of(conn, pattern_id)

    def remove(self, conn: sqlite3.Connection, paths: Paths) -> None:
        for folder_name, stored_path in self._files:
            remove_stored_file(paths, folder_name, stored_path)
        for pattern_id, image_ids in self._images.items():
            remove_derivatives(paths, pattern_id, image_ids)
        for deleted in self.deleted:
            delete_from_disk(conn, paths, deleted)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def _read_source(conn: sqlite3.Connection, paths: Paths, pattern_id: int) -> _Source:
    ensure_pattern_idle(conn, paths, pattern_id)
    return _Source(
        pattern=get_pattern(conn, pattern_id),
        designs=tuple(list_designs(conn, pattern_id)),
        files=tuple(list_files(conn, pattern_id)),
        images=tuple(list_images(conn, pattern_id)),
        zips=tuple(list_zips(conn, pattern_id)),
        tags=tuple(sorted(list_pattern_tag_names(conn, pattern_id))),
    )


def _check_groups(source: _Source, groups: Sequence[Sequence[int]]) -> None:
    known = {design["id"] for design in source.designs}
    named = [design_id for group in groups for design_id in group]
    foreign = set(named) - known
    if foreign:
        raise InvalidSplit(source.pattern["id"])
    if len(named) != len(set(named)) or (len(groups) == 1 and len(named) == len(known)):
        raise InvalidSplit(source.pattern["id"])


def _titles_after_designs(source: _Source, groups: Sequence[Sequence[int]]) -> list[_PartTitle]:
    titles = []
    for group in groups:
        designs = [design for design in source.designs if design["id"] in set(group)]
        title = _title_of_part(source, designs)
        titles.append(_PartTitle(title, title, "design_name", designs[0]["name"]))
    return titles


def _titles_after_zips(source: _Source, groups: Sequence[Sequence[int]]) -> list[_PartTitle]:
    by_designs = {
        frozenset(entry.design_ids): entry
        for entry in designs_by_zip(source.designs, source.files, source.zips)
    }
    titles = []
    for group in groups:
        entry = by_designs.get(frozenset(group))
        if entry is None:
            raise InvalidSplit(source.pattern["id"])
        zip_name = entry.zip["name"]
        titles.append(_PartTitle(entry.title, clean_zip_name(zip_name), "zip_name", zip_name))
    return titles


def _part_of_set(
    source: _Source,
    design_ids: set[int],
    title: _PartTitle,
    new_id: int,
    created_at: str,
    *,
    asks_ai: bool,
) -> _NewPattern:
    pattern = source.pattern
    designs = [design for design in source.designs if design["id"] in design_ids]
    zips = _zips_of_part(source, design_ids)
    zip_checksums = {row["sha256"] for row in zips}
    files = [
        file
        for file in source.files
        if file["design_id"] in design_ids
        or (
            file["design_id"] is None
            and (file["zip_sha256"] is None or file["zip_sha256"] in zip_checksums)
        )
    ]
    images = _images_with(source, design_ids, files)
    others = {design["id"] for design in source.designs} - design_ids
    zips_of_others = _zips_of_designs(source, others)
    folder = pattern["folder_name"]
    return _NewPattern(
        id=new_id,
        title=title.title,
        title_suggestion=title.suggestion,
        title_suggestion_source=title.source,
        title_suggestion_detail=title.detail,
        status="to_review",
        category_id=pattern["category_id"],
        notes=pattern["notes"],
        tags=source.tags,
        ai_state=None if asks_ai else _suggestions_without_title(pattern["ai_state"]),
        asks_ai=asks_ai,
        created_at=created_at,
        designs=tuple((design, design["name"]) for design in designs),
        files=tuple(_PlacedFile(file, folder, file["stored_path"]) for file in files),
        zips=tuple(
            _PlacedZip(
                row,
                folder,
                row["name"],
                title=row["title"],
                is_partial=bool(row["is_partial"]) or row["sha256"] in zips_of_others,
            )
            for row in zips
        ),
        images=images,
        cover_image_id=_first_stitch_image(designs, images),
        file_sorting_version=pattern["file_sorting_version"],
    )


def _zips_of_part(source: _Source, design_ids: set[int]) -> list[sqlite3.Row]:
    """The ZIPs the designs came in, and those that no design of the set came in.

    A set merged from several ZIPs hands each part only its own ZIP, photos and instructions,
    and nothing gets lost with the set.
    """
    own = _zips_of_designs(source, design_ids)
    of_designs = _zips_of_designs(source, {design["id"] for design in source.designs})
    return [row for row in source.zips if row["sha256"] in own or row["sha256"] not in of_designs]


def _title_of_part(source: _Source, designs: Sequence[sqlite3.Row]) -> str:
    motifs = motifs_of(source.designs)
    chosen = {design["id"]: design for design in designs}
    titles = []
    for motif in motifs:
        members = [chosen[design_id] for design_id in motif.design_ids if design_id in chosen]
        if len(members) == 1 and len(motif.design_ids) > 1:
            titles.append(title_of_design(source.pattern["title"], members[0], motifs))
        elif members:
            titles.append(motif.title or source.pattern["title"])
    return ", ".join(dict.fromkeys(titles))[:TITLE_MAX_LENGTH].rstrip(", ")


def _zips_of_designs(source: _Source, design_ids: set[int]) -> set[str]:
    return {file["zip_sha256"] for file in source.files if file["design_id"] in design_ids}


def _suggestions_without_title(ai_state: str | None) -> str | None:
    """The suggested category and tags fit every part, the suggested title names the set."""
    if ai_state is None:
        return None
    suggestions = json.loads(ai_state)
    if suggestions["status"] != "ready":
        return None
    return json.dumps({**suggestions, "title": None})


def _images_with(
    source: _Source, design_ids: set[int], files: Sequence[sqlite3.Row]
) -> tuple[sqlite3.Row, ...]:
    file_ids = {file["id"] for file in files}
    return tuple(
        image
        for image in source.images
        if image["design_id"] in design_ids or image["file_id"] in file_ids
    )


def _first_stitch_image(
    designs: Sequence[sqlite3.Row], images: Sequence[sqlite3.Row]
) -> int | None:
    """Parts of a set share its photos, so their own stitches tell them apart in the library."""
    by_design = {image["design_id"]: image["id"] for image in images if image["kind"] == "stitch"}
    return next((by_design[row["id"]] for row in designs if row["id"] in by_design), None)


def _zips_still_split(conn: sqlite3.Connection, sources: Sequence[_Source]) -> set[str]:
    """The split ZIPs the merge does not bring back together."""
    split_zips = {row["sha256"] for source in sources for row in source.zips if row["is_partial"]}
    holders = Counter(row["sha256"] for source in sources for row in source.zips)
    return {
        checksum
        for checksum in split_zips
        if holders[checksum] == 1 or holders[checksum] < count_patterns_with_zip(conn, checksum)
    }


def _merged_set(
    sources: Sequence[_Source], new_id: int, title: str, partial_zips: set[str]
) -> _NewPattern:
    main = sources[0].pattern
    designs = [design for source in sources for design in source.designs]
    names = _unique_design_names([design["name"] for design in designs])
    files = _merged_files(sources)
    file_ids = {file.row["id"] for file in files}
    notes = dict.fromkeys(
        source.pattern["notes"].strip() for source in sources if source.pattern["notes"].strip()
    )
    tags = {tag.casefold(): tag for source in sources for tag in source.tags}
    return _NewPattern(
        id=new_id,
        title=title,
        title_suggestion=title,
        title_suggestion_source=main["title_suggestion_source"],
        title_suggestion_detail=main["title_suggestion_detail"],
        status="saved",
        category_id=main["category_id"],
        notes=NOTES_SEPARATOR.join(notes),
        tags=tuple(tags.values()),
        ai_state=None,
        asks_ai=False,
        created_at=main["created_at"],
        designs=tuple(zip(designs, names, strict=True)),
        files=tuple(files),
        zips=tuple(_merged_zips(sources, partial_zips)),
        images=tuple(
            image
            for source in sources
            for image in source.images
            if image["kind"] == "stitch" or image["file_id"] in file_ids
        ),
        cover_image_id=main["cover_image_id"],
        file_sorting_version=min(source.pattern["file_sorting_version"] for source in sources),
    )


def _unique_design_names(names: Sequence[str]) -> list[str]:
    taken: set[str] = set()
    unique = []
    for name in names:
        candidate, number = name, 1
        while candidate.casefold() in taken:
            number += 1
            suffix = f" ({number})"
            candidate = f"{name[: DESIGN_NAME_MAX_LENGTH - len(suffix)]}{suffix}"
        taken.add(candidate.casefold())
        unique.append(candidate)
    return unique


def _merged_files(sources: Sequence[_Source]) -> list[_PlacedFile]:
    """All files at paths that do not collide; photos and documents of a shared ZIP come once."""
    present = {
        _origin(file)
        for source in sources
        for file in source.files
        if file["design_id"] is not None
    }
    names = FolderNames()
    placed = []
    for source in sources:
        for file in source.files:
            if file["design_id"] is None:
                if _origin(file) in present:
                    continue
                present.add(_origin(file))
            path = names.claim_file(PurePosixPath(), PurePosixPath(file["stored_path"]))
            placed.append(_PlacedFile(file, source.pattern["folder_name"], path.as_posix()))
    return placed


def _origin(file: sqlite3.Row) -> tuple:
    """Equal for copies of one file of one ZIP; a file without a known ZIP equals only itself."""
    if file["zip_sha256"] is None:
        return (file["id"],)
    return file["zip_sha256"], file["original_path"], file["sha256"]


def _merged_zips(sources: Sequence[_Source], partial_zips: set[str]) -> list[_PlacedZip]:
    zips: dict[str, tuple[sqlite3.Row, str]] = {}
    for source in sources:
        for row in source.zips:
            zips.setdefault(row["sha256"], (row, source.pattern["folder_name"]))
    names = unique_file_names(row["name"] for row, _ in zips.values())
    titles = _titles_of_merged_zips(sources)
    return [
        _PlacedZip(
            row, folder, name, title=titles.get(checksum), is_partial=checksum in partial_zips
        )
        for (checksum, (row, folder)), name in zip(zips.items(), names, strict=True)
    ]


def _titles_of_merged_zips(sources: Sequence[_Source]) -> dict[str, str | None]:
    """The title of the pattern each ZIP belongs to, unless several patterns share the ZIP."""
    titles: dict[str, list[str | None]] = defaultdict(list)
    for source in sources:
        own = designs_by_zip(source.designs, source.files, source.zips)
        for entry in own:
            is_whole_pattern = len(own) == 1
            titles[entry.zip["sha256"]].append(
                source.pattern["title"] if is_whole_pattern else entry.zip["title"]
            )
    return {checksum: found[0] for checksum, found in titles.items() if len(found) == 1}


def _write_folder(paths: Paths, new: _NewPattern) -> None:
    folder = new.folder_name
    paths.pattern_files_dir(folder).mkdir(parents=True)
    for file in new.files:
        _link_inside(
            paths.pattern_files_dir(file.source_folder),
            file.row["stored_path"],
            paths.pattern_files_dir(folder) / file.name,
        )
    for row in new.zips:
        _link_inside(
            paths.pattern_original_dir(row.source_folder),
            row.row["name"],
            paths.pattern_original_dir(folder) / row.name,
        )


def _link_inside(source_dir: Path, relative_path: str, target: Path) -> None:
    """Link a file of the library; one someone removed by hand stays missing in the new pattern."""
    root = source_dir.resolve()
    source = (root / relative_path).resolve()
    if not source.is_relative_to(root) or not source.is_file():
        logger.warning("%s is missing in the library and was left out", root / relative_path)
        return
    _link_or_copy(source, target)


def _link_or_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def _insert(conn: sqlite3.Connection, paths: Paths, new: _NewPattern) -> None:
    insert_pattern(
        conn,
        pattern_id=new.id,
        title=new.title,
        folder_name=new.folder_name,
        title_suggestion=new.title_suggestion,
        title_suggestion_source=new.title_suggestion_source,
        title_suggestion_detail=new.title_suggestion_detail,
        file_sorting_version=new.file_sorting_version,
    )
    own = {"pattern_id": new.id}
    for row in new.zips:
        changes = {"name": row.name, "title": row.title, "is_partial": row.is_partial}
        copy_row(conn, "pattern_zips", row.row, own | changes)
    design_ids = {
        row["id"]: copy_row(
            conn, "designs", row, own | {"name": name, "preview_source_file_id": None}
        )
        for row, name in new.designs
    }
    file_ids = {
        file.row["id"]: copy_row(
            conn,
            "files",
            file.row,
            own | {"design_id": design_ids.get(file.row["design_id"]), "stored_path": file.name},
        )
        for file in new.files
    }
    for row, _ in new.designs:
        set_preview_source(conn, design_ids[row["id"]], file_ids.get(row["preview_source_file_id"]))
    image_ids = _insert_images(conn, paths, new, design_ids, file_ids)
    for file in new.files:
        if file.row["page_preview_width_px"] is not None:
            _link_preview(
                paths.page_preview(file.row["pattern_id"], file.row["id"]),
                paths.page_preview(new.id, file_ids[file.row["id"]]),
            )
    conn.execute(
        "UPDATE patterns SET status = ?, category_id = ?, notes = ?, ai_state = ?,"
        " created_at = ?, kept_as_set = 1 WHERE id = ?",
        (new.status, new.category_id, new.notes, new.ai_state, new.created_at, new.id),
    )
    set_cover(conn, new.id, image_ids.get(new.cover_image_id) or choose_default_cover(conn, new.id))
    set_pattern_tags(conn, new.id, new.tags)
    if new.asks_ai:
        queue_suggestions(conn, new.id)


def _insert_images(
    conn: sqlite3.Connection,
    paths: Paths,
    new: _NewPattern,
    design_ids: dict[int, int],
    file_ids: dict[int, int],
) -> dict[int, int]:
    image_ids = {}
    for image in new.images:
        image_id = copy_row(
            conn,
            "images",
            image,
            {
                "pattern_id": new.id,
                "design_id": design_ids.get(image["design_id"]),
                "file_id": file_ids.get(image["file_id"]),
            },
        )
        image_ids[image["id"]] = image_id
        for size in DERIVATIVE_SIZES:
            _link_preview(
                paths.image_derivative(image["pattern_id"], image["id"], size),
                paths.image_derivative(new.id, image_id, size),
            )
    return image_ids


def _link_preview(source: Path, target: Path) -> None:
    if source.is_file():
        _link_or_copy(source, target)


def _discard(conn: sqlite3.Connection, paths: Paths, new_patterns: Sequence[_NewPattern]) -> None:
    for new in new_patterns:
        try:
            delete_pattern_folder(paths, new.folder_name, new.id)
        except OSError:
            logger.warning("Folder %r stays until the next start", new.folder_name, exc_info=True)
            continue
        forget_tombstone(conn, new.folder_name)
