import argparse
import json
import re
import sys
import tempfile
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import asdict
from pathlib import Path, PurePosixPath

from hoopshelf.ingest.classify import classify_file
from hoopshelf.ingest.documents import read_document
from hoopshelf.ingest.errors import IngestError
from hoopshelf.ingest.grouping import EmbroideryFile, group_designs, natural_sort_key
from hoopshelf.ingest.needs_look import assess_designs
from hoopshelf.ingest.titles import TitleSuggestion, suggest_title
from hoopshelf.ingest.unpack import UnpackedFile, unpack_zip
from hoopshelf.ingest.zipnames import numbered_component, sanitize_component
from hoopshelf.previews.embroidery import choose_preview_source, describe, render_stitch_preview

_PATH_SEPARATORS = re.compile(r"[/\\]")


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
    classified = [(file, *classify_file(file.stored_path.name)) for file in result.files]
    embroidery_files = [
        EmbroideryFile(file.stored_path, file_format, file.original_path)
        for file, kind, file_format in classified
        if kind == "embroidery" and file_format is not None
    ]
    instruction_paths = [file.stored_path for file, kind, _ in classified if kind == "instruction"]
    return {
        "files": [_file_entry(file, kind, file_format) for file, kind, file_format in classified],
        "skipped_system_files": result.skipped_system_files,
        "designs": _design_entries(embroidery_files, files_root, previews_dir, preferred_format),
        "title": asdict(_suggest_title(zip_path, files_root, instruction_paths)),
    }


def _file_entry(file: UnpackedFile, kind: str, file_format: str | None) -> dict:
    return {
        "original_path": file.original_path,
        "stored_path": file.stored_path.as_posix(),
        "kind": kind,
        "format": file_format,
        "size_bytes": file.size_bytes,
        "sha256": file.sha256,
    }


def _design_entries(
    embroidery_files: list[EmbroideryFile],
    files_root: Path,
    previews_dir: Path | None,
    preferred_format: str,
) -> list[dict]:
    designs = group_designs(embroidery_files)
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
        source = choose_preview_source(design.files, files_root, preferred_format)
        info = describe(source[1]) if source else None
        if source and previews_dir is not None:
            previews_dir.mkdir(parents=True, exist_ok=True)
            render_stitch_preview(source[1], previews_dir / preview_names[index])
        entries.append(
            {
                "name": design.name,
                "formats": sorted(file.format for file in design.files),
                "missing_formats": list(assessment.missing_formats),
                "duplicate_formats": list(assessment.duplicate_formats),
                "likely_match": (
                    designs[assessment.likely_match].name
                    if assessment.likely_match is not None
                    else None
                ),
                "preview_source": source[0].stored_path.as_posix() if source else None,
                "width_mm": info.width_mm if info else None,
                "height_mm": info.height_mm if info else None,
                "stitch_count": info.stitch_count if info else None,
                "color_count": info.color_count if info else None,
            }
        )
    return entries


def _preview_names(design_names: Iterable[str]) -> list[str]:
    taken: set[str] = set()
    names = []
    for design_name in design_names:
        base = f"{sanitize_component(_PATH_SEPARATORS.sub('_', design_name))}.png"
        name, number = base, 2
        while name.casefold() in taken:
            name = numbered_component(base, number)
            number += 1
        taken.add(name.casefold())
        names.append(name)
    return names


def _suggest_title(
    zip_path: Path, files_root: Path, instruction_paths: list[PurePosixPath]
) -> TitleSuggestion:
    pdf_paths = sorted(
        (path for path in instruction_paths if path.suffix.lower() == ".pdf"),
        key=lambda path: (len(path.parent.parts), natural_sort_key(path.name), path.name),
    )
    return suggest_title(zip_path.name, _pdf_headings(files_root, pdf_paths))


def _pdf_headings(files_root: Path, pdf_paths: list[PurePosixPath]) -> Iterator[str | None]:
    for path in pdf_paths:
        document = read_document(files_root / path)
        heading = document.heading if document else None
        yield heading
        if heading:
            return


def _print_json(payload: dict) -> None:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    sys.exit(main())
