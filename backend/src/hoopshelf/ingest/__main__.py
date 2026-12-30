import argparse
import json
import sys
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import asdict
from pathlib import Path

from hoopshelf.ingest.documents import read_document
from hoopshelf.ingest.errors import IngestError
from hoopshelf.ingest.grouping import DesignGroup, group_designs
from hoopshelf.ingest.motifs import SizedDesign, find_motifs
from hoopshelf.ingest.needs_look import assess_designs
from hoopshelf.ingest.reading import (
    ClassifiedFile,
    classify_unpacked,
    embroidery_files,
    instruction_paths,
    read_design,
    sort_companions,
    sort_instructions,
    suggest_title_from_files,
)
from hoopshelf.ingest.unpack import unpack_zip
from hoopshelf.ingest.zipnames import (
    numbered_component,
    replace_path_separators,
    sanitize_component,
)
from hoopshelf.previews.embroidery import render_stitch_preview


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    if not arguments.zip_path.is_file():
        parser.error(f"ZIP file does not exist: {arguments.zip_path}")
    if arguments.out is not None and arguments.out.exists() and any(arguments.out.iterdir()):
        parser.error(f"--out folder is not empty: {arguments.out}")
    try:
        report = _inspect(arguments.zip_path, arguments.out, arguments.preferred_format)
    except IngestError as error:
        _print_json({"error": {"code": error.code, "params": error.params}})
        return 1
    _print_json(report)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m hoopshelf.ingest",
        description="Unpack a ZIP archive and show what Hoopshelf derives from it.",
    )
    parser.add_argument("zip_path", type=Path, metavar="ZIP")
    parser.add_argument(
        "--out",
        type=Path,
        metavar="DIR",
        help="keep the unpacked files in DIR/files and the stitch previews in DIR/previews",
    )
    parser.add_argument(
        "--preferred-format",
        type=str.upper,
        default="PES",
        metavar="FORMAT",
        help="embroidery format to prefer for previews (default: PES)",
    )
    return parser


def _inspect(zip_path: Path, out: Path | None, preferred_format: str) -> dict:
    if out is not None:
        return _analyze(zip_path, out / "files", out / "previews", preferred_format)
    with tempfile.TemporaryDirectory(prefix="hoopshelf-inspect-") as scratch:
        return _analyze(zip_path, Path(scratch) / "files", None, preferred_format)


def _analyze(
    zip_path: Path, files_root: Path, previews_dir: Path | None, preferred_format: str
) -> dict:
    result = unpack_zip(zip_path, files_root)
    classified = classify_unpacked(result.files)
    groups = group_designs(embroidery_files(classified))
    files, design_of_companion = sort_companions(classified, groups)
    design_of_instruction = sort_instructions(files, groups)
    title = suggest_title_from_files(
        zip_path.name,
        groups,
        instruction_paths(classified),
        design_of_instruction,
        lambda path: _pdf_heading(files_root / path),
    )
    designs = _design_entries(groups, files_root, previews_dir, preferred_format)
    for path, position in design_of_companion.items():
        designs[position]["companions"].append(path.as_posix())
    for path, position in design_of_instruction.items():
        designs[position]["instructions"].append(path.as_posix())
    return {
        "files": [_file_entry(file) for file in files],
        "skipped_system_files": result.skipped_system_files,
        "designs": designs,
        "motifs": _motif_entries(designs),
        "title": asdict(title),
    }


def _file_entry(file: ClassifiedFile) -> dict:
    return {
        "original_path": file.unpacked.original_path,
        "stored_path": file.unpacked.stored_path.as_posix(),
        "kind": file.kind,
        "format": file.format,
        "size_bytes": file.unpacked.size_bytes,
        "sha256": file.unpacked.sha256,
    }


def _design_entries(
    designs: list[DesignGroup],
    files_root: Path,
    previews_dir: Path | None,
    preferred_format: str,
) -> list[dict]:
    assessments = assess_designs(
        {
            index: (design.name, [file.format for file in design.files])
            for index, design in enumerate(designs)
        }
    )
    preview_names = _preview_names(design.name for design in designs)
    entries = []
    for index, design in enumerate(designs):
        assessment = assessments[index]
        reading = read_design(design, files_root, preferred_format)
        info = reading.info
        if reading.pattern is not None and previews_dir is not None:
            render_stitch_preview(reading.pattern, previews_dir / preview_names[index])
        entries.append(
            {
                "name": design.name,
                "formats": sorted(file.format for file in design.files),
                "companions": [],
                "instructions": [],
                "missing_formats": list(assessment.missing_formats),
                "duplicate_formats": list(assessment.duplicate_formats),
                "likely_match": (
                    designs[assessment.likely_match].name
                    if assessment.likely_match is not None
                    else None
                ),
                "preview_source": (
                    reading.source.stored_path.as_posix() if reading.source else None
                ),
                "width_mm": info.width_mm if info else None,
                "height_mm": info.height_mm if info else None,
                "stitch_count": info.stitch_count if info else None,
                "color_count": info.color_count if info else None,
            }
        )
    return entries


def _motif_entries(designs: list[dict]) -> list[dict]:
    motifs = find_motifs(
        [
            SizedDesign(index, design["name"], design["width_mm"], design["height_mm"])
            for index, design in enumerate(designs)
        ]
    )
    return [
        {"title": motif.title, "designs": [designs[index]["name"] for index in motif.design_ids]}
        for motif in motifs
    ]


def _preview_names(design_names: Iterable[str]) -> list[str]:
    taken: set[str] = set()
    names = []
    for design_name in design_names:
        base = f"{sanitize_component(replace_path_separators(design_name))}.png"
        name, number = base, 2
        while name.casefold() in taken:
            name = numbered_component(base, number)
            number += 1
        taken.add(name.casefold())
        names.append(name)
    return names


def _pdf_heading(path: Path) -> str | None:
    document = read_document(path)
    return document.heading if document else None


def _print_json(payload: dict) -> None:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    sys.exit(main())
