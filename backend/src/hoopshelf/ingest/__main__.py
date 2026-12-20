import argparse
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from hoopshelf.ingest.classify import classify_file
from hoopshelf.ingest.errors import IngestError
from hoopshelf.ingest.unpack import UnpackResult, unpack_zip


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    if not arguments.zip_path.is_file():
        parser.error(f"ZIP file does not exist: {arguments.zip_path}")
    if arguments.out is not None and arguments.out.exists() and any(arguments.out.iterdir()):
        parser.error(f"--out folder is not empty: {arguments.out}")
    try:
        report = _inspect(arguments.zip_path, arguments.out)
    except IngestError as error:
        _print_json({"error": {"code": error.code, "params": error.params}})
        return 1
    _print_json(report)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m hoopshelf.ingest", description="Unpack and classify a ZIP archive."
    )
    parser.add_argument("zip_path", type=Path, metavar="ZIP")
    parser.add_argument("--out", type=Path, metavar="DIR", help="keep the unpacked files in DIR")
    return parser


def _inspect(zip_path: Path, out: Path | None) -> dict:
    if out is not None:
        return _report(unpack_zip(zip_path, out))
    with tempfile.TemporaryDirectory(prefix="hoopshelf-inspect-") as scratch:
        return _report(unpack_zip(zip_path, Path(scratch) / "unpacked"))


def _report(result: UnpackResult) -> dict:
    files = []
    for file in result.files:
        kind, file_format = classify_file(file.stored_path.name)
        files.append(
            {
                "original_path": file.original_path,
                "stored_path": file.stored_path.as_posix(),
                "kind": kind,
                "format": file_format,
                "size_bytes": file.size_bytes,
                "sha256": file.sha256,
            }
        )
    return {"files": files, "skipped_system_files": result.skipped_system_files}


def _print_json(payload: dict) -> None:
    json.dump(payload, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    sys.exit(main())
