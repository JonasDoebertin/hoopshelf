import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, Request

import hoopshelf
from hoopshelf.about import (
    LICENSE,
    MAKER_NAME,
    MAKER_URL,
    REPOSITORY_URL,
    release_notes_url,
)
from hoopshelf.about.licenses import (
    LicenseEntry,
    LicenseIndex,
    build_license_index,
    collect_python_licenses,
    read_interface_licenses,
    read_own_license_text,
)
from hoopshelf.about.updates import UpdateChecker, is_release_version
from hoopshelf.api.deps import get_db
from hoopshelf.api.errors import ApiError
from hoopshelf.api.schemas import (
    AboutOut,
    LicensedPackageOut,
    LicenseGroupOut,
    LicenseListOut,
    LicenseTextOut,
    UpdateStatusOut,
)
from hoopshelf.settings.store import load_settings

router = APIRouter(prefix="/api")


def license_index(request: Request) -> LicenseIndex:
    return build_license_index(
        collect_python_licenses(),
        read_interface_licenses(request.app.state.config.frontend_dir),
        read_own_license_text(),
        hoopshelf.__version__,
    )


def package_out(entry: LicenseEntry) -> LicensedPackageOut:
    return LicensedPackageOut(
        id=entry.id, name=entry.name, version=entry.version, license=entry.license
    )


@router.get("/about", operation_id="get_about", response_model=AboutOut)
def get_about(request: Request) -> AboutOut:
    version = hoopshelf.__version__
    is_release = is_release_version(version)
    return AboutOut(
        version=version,
        revision=hoopshelf.__revision__,
        is_release=is_release,
        maker_name=MAKER_NAME,
        maker_url=MAKER_URL,
        repository_url=REPOSITORY_URL,
        release_notes_url=release_notes_url(version) if is_release else None,
        license=LICENSE,
        library_count=license_index(request).library_count,
    )


@router.get("/about/update", operation_id="get_update_status", response_model=UpdateStatusOut)
def get_update_status(
    request: Request, conn: Annotated[sqlite3.Connection, Depends(get_db)], refresh: bool = False
) -> UpdateStatusOut:
    """Plain `def`, so a slow GitHub holds up a worker thread and nothing else."""
    checker: UpdateChecker = request.app.state.update_checker
    status = checker.check(enabled=load_settings(conn).update_check_enabled, refresh=refresh)
    return UpdateStatusOut(
        state=status.state,
        latest_version=status.latest_version,
        latest_release_notes_url=status.latest_release_notes_url,
        checked_at=status.checked_at,
    )


@router.get("/about/licenses", operation_id="list_licenses", response_model=LicenseListOut)
def list_licenses(request: Request) -> LicenseListOut:
    index = license_index(request)
    return LicenseListOut(
        groups=[
            LicenseGroupOut(id=group, packages=[package_out(entry) for entry in index.group(group)])
            for group in ("app", "interface")
        ]
    )


@router.get(
    "/about/licenses/{license_id}", operation_id="get_license", response_model=LicenseTextOut
)
def get_license(license_id: int, request: Request) -> LicenseTextOut:
    entry = license_index(request).get(license_id)
    if entry is None:
        raise ApiError(404, "license_not_found")
    return LicenseTextOut(**package_out(entry).model_dump(), text=entry.text)
