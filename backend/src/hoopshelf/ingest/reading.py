from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath

from pyembroidery import EmbPattern

from hoopshelf.ingest.classify import FileKind, classify_file
from hoopshelf.ingest.companions import (
    EXP,
    DesignsByFileName,
    design_of_companion,
    format_of_other_file,
)
from hoopshelf.ingest.grouping import DesignGroup, EmbroideryFile
from hoopshelf.ingest.titles import (
    TitleSuggestion,
    folder_of_all,
    pdfs_in_title_order,
    suggest_title,
)
from hoopshelf.ingest.unpack import UnpackedFile
from hoopshelf.previews.embroidery import DesignInfo, choose_preview_source, describe


@dataclass(frozen=True)
class ClassifiedFile:
    unpacked: UnpackedFile
    kind: FileKind
    format: str | None


@dataclass(frozen=True)
class DesignReading:
    source: EmbroideryFile | None
    pattern: EmbPattern | None
    info: DesignInfo | None


def classify_unpacked(files: Iterable[UnpackedFile]) -> list[ClassifiedFile]:
    return [ClassifiedFile(file, *classify_file(file.stored_path.name)) for file in files]


def embroidery_files(classified: Iterable[ClassifiedFile]) -> list[EmbroideryFile]:
    return [
        EmbroideryFile(file.unpacked.stored_path, file.format, file.unpacked.original_path)
        for file in classified
        if file.kind == "embroidery" and file.format is not None
    ]


def instruction_paths(classified: Iterable[ClassifiedFile]) -> list[PurePosixPath]:
    return [file.unpacked.stored_path for file in classified if file.kind == "instruction"]


def sort_companions(
    files: Iterable[ClassifiedFile], designs: Sequence[DesignGroup]
) -> tuple[list[ClassifiedFile], dict[PurePosixPath, int]]:
    """The files with the companions of an EXP marked, and the design of each companion.

    Designs are given as their position; a companion picture no longer counts as a photo.
    """
    exp_files = DesignsByFileName(
        (file.original_path, position)
        for position, design in enumerate(designs)
        for file in design.files
        if file.format == EXP
    )
    sorted_files = []
    design_of_file = {}
    for file in files:
        design = design_of_companion(exp_files, file.unpacked.original_path)
        if design is None:
            sorted_files.append(file)
            continue
        stored_path = file.unpacked.stored_path
        design_of_file[stored_path] = design
        sorted_files.append(
            replace(file, kind="other", format=format_of_other_file(stored_path.name))
        )
    return sorted_files, design_of_file


def read_design(design: DesignGroup, files_root: Path, preferred_format: str) -> DesignReading:
    chosen = choose_preview_source(design.files, files_root, preferred_format)
    if chosen is None:
        return DesignReading(source=None, pattern=None, info=None)
    source, pattern = chosen
    return DesignReading(source=source, pattern=pattern, info=describe(pattern))


def measurement_columns(info: DesignInfo | None) -> dict[str, float | int | None]:
    """The measurement columns of a design; all None when no file of it reads."""
    if info is None:
        return dict.fromkeys(("width_mm", "height_mm", "stitch_count", "color_count"))
    return {
        "width_mm": info.width_mm,
        "height_mm": info.height_mm,
        "stitch_count": info.stitch_count,
        "color_count": info.color_count,
    }


def suggest_title_from_files(
    zip_name: str,
    designs: Sequence[DesignGroup],
    instructions: Sequence[PurePosixPath],
    heading_of: Callable[[PurePosixPath], str | None],
) -> TitleSuggestion:
    """Suggest a title, asking for PDF headings only until one fits."""
    headings = (heading_of(path) for path in pdfs_in_title_order(instructions))
    return suggest_title(
        zip_name,
        headings,
        folder_name=folder_of_all([file.stored_path for group in designs for file in group.files]),
        design_names=[group.name for group in designs],
    )
