import json
import os
import re
from dataclasses import dataclass
from functools import cache
from importlib import metadata
from pathlib import Path
from typing import Literal

HOOPSHELF_PACKAGE = "hoopshelf"
MAX_LICENSE_FIELD_LENGTH = 100
LICENSE_FILE_NAMES = ("license", "licence", "copying")
LICENSE_FILE_ENV = "HOOPSHELF_LICENSE_FILE"
DEFAULT_LICENSE_FILE = Path("/app/LICENSE")
REPOSITORY_LICENSE_FILE = Path(__file__).resolve().parents[4] / "LICENSE"

LicenseGroup = Literal["app", "interface"]


@dataclass(frozen=True)
class LicensedPackage:
    name: str
    version: str
    license: str
    text: str


@dataclass(frozen=True)
class LicenseEntry:
    id: int
    group: LicenseGroup | None
    name: str
    version: str
    license: str
    text: str


@dataclass(frozen=True)
class LicenseIndex:
    entries: tuple[LicenseEntry, ...]

    def group(self, group: LicenseGroup) -> list[LicenseEntry]:
        return [entry for entry in self.entries if entry.group == group]

    def get(self, license_id: int) -> LicenseEntry | None:
        return next((entry for entry in self.entries if entry.id == license_id), None)

    @property
    def library_count(self) -> int:
        return sum(1 for entry in self.entries if entry.group is not None)


def license_of(distribution: metadata.Distribution) -> str:
    fields = distribution.metadata
    expression = (fields.get("License-Expression") or "").strip()
    if expression:
        return expression
    field = (fields.get("License") or "").strip()
    if field and "\n" not in field and len(field) <= MAX_LICENSE_FIELD_LENGTH:
        return field
    return _license_from_classifiers(fields.get_all("Classifier") or [])


def _license_from_classifiers(classifiers: list[str]) -> str:
    names = [
        classifier.rsplit(" :: ", 1)[-1].removesuffix(" License")
        for classifier in classifiers
        if classifier.startswith("License :: ") and not classifier.endswith(" :: OSI Approved")
    ]
    return " OR ".join(dict.fromkeys(names)) or "UNKNOWN"


def license_text_of(distribution: metadata.Distribution, license_name: str) -> str:
    files = sorted((file for file in distribution.files or [] if _is_license_file(file)), key=str)
    if not files:
        return f"{license_name} license; no license file was shipped with this package."
    return "\n\n".join(
        file.read_binary().decode("utf-8", errors="replace").strip() for file in files
    )


def _is_license_file(file: metadata.PackagePath) -> bool:
    name = file.name.lower()
    if name.endswith((".py", ".pyc")):
        return False
    return name.startswith(LICENSE_FILE_NAMES) or "licenses" in file.parent.parts


def _runtime_requirement_names(distribution: metadata.Distribution) -> list[str]:
    names = []
    for requirement in distribution.requires or []:
        specification, _, marker = requirement.partition(";")
        if "extra" in marker:
            continue
        match = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", specification.strip())
        if match:
            names.append(_canonical(match.group()))
    return names


def _canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


@cache
def collect_python_licenses() -> list[LicensedPackage]:
    pending = [HOOPSHELF_PACKAGE]
    seen: set[str] = set()
    packages = []
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        try:
            distribution = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        pending.extend(_runtime_requirement_names(distribution))
        if name != HOOPSHELF_PACKAGE:
            license_name = license_of(distribution)
            packages.append(
                LicensedPackage(
                    name=distribution.metadata["Name"],
                    version=distribution.version,
                    license=license_name,
                    text=license_text_of(distribution, license_name),
                )
            )
    return packages


@cache
def read_interface_licenses(frontend_dir: Path | None) -> list[LicensedPackage]:
    if frontend_dir is None:
        return []
    try:
        entries = json.loads((frontend_dir / "licenses.json").read_text(encoding="utf-8"))
        return [LicensedPackage(**entry) for entry in entries]
    except OSError, ValueError, TypeError:
        return []


@cache
def read_own_license_text() -> str:
    configured = Path(os.environ.get(LICENSE_FILE_ENV, DEFAULT_LICENSE_FILE))
    for path in (configured, REPOSITORY_LICENSE_FILE):
        if path.is_file():
            return path.read_text(encoding="utf-8").strip()
    return "MIT"


def build_license_index(
    python: list[LicensedPackage],
    interface: list[LicensedPackage],
    own_text: str,
    version: str,
) -> LicenseIndex:
    entries = [LicenseEntry(0, None, "Hoopshelf", version, "MIT", own_text)]
    for group, packages in (("app", python), ("interface", interface)):
        for package in sorted(packages, key=lambda package: package.name.lower()):
            entries.append(
                LicenseEntry(
                    len(entries),
                    group,
                    package.name,
                    package.version,
                    package.license,
                    package.text,
                )
            )
    return LicenseIndex(tuple(entries))
