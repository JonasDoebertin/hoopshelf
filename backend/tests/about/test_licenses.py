from email.message import Message
from pathlib import PurePosixPath

import pytest

from hoopshelf.about.licenses import (
    collect_python_licenses,
    license_of,
    license_text_of,
    read_interface_licenses,
)


class FakeFile(PurePosixPath):
    def read_binary(self) -> bytes:
        return CONTENTS[str(self)].encode()


CONTENTS: dict[str, str] = {}


class FakeDistribution:
    def __init__(self, *, fields: dict[str, str] | None = None, classifiers=(), files=()):
        self.metadata = Message()
        for key, value in (fields or {}).items():
            self.metadata[key] = value
        for classifier in classifiers:
            self.metadata["Classifier"] = classifier
        self.files = [FakeFile(name) for name in files]
        CONTENTS.update({name: f"text of {name}" for name in files})


def test_license_from_expression_field_and_classifier():
    assert license_of(FakeDistribution(fields={"License-Expression": "MIT"})) == "MIT"
    assert (
        license_of(FakeDistribution(classifiers=["License :: OSI Approved :: BSD License"]))
        == "BSD"
    )
    assert license_of(FakeDistribution(fields={"License": "Apache-2.0"})) == "Apache-2.0"
    full_text = "Permission is hereby granted, free of charge, to any person.\n" * 10
    assert (
        license_of(
            FakeDistribution(
                fields={"License": full_text},
                classifiers=["License :: OSI Approved :: MIT License"],
            )
        )
        == "MIT"
    )


def test_license_text_from_dist_files():
    distribution = FakeDistribution(
        files=[
            "pkg/__init__.py",
            "pkg-1.0.dist-info/METADATA",
            "pkg-1.0.dist-info/licenses/LICENSE",
            "pkg-1.0.dist-info/licenses/NOTICE",
            "pkg-1.0.dist-info/COPYING.txt",
            "pkg/licence.md",
        ]
    )

    text = license_text_of(distribution, "MIT")

    assert text == "\n\n".join(
        f"text of {name}"
        for name in (
            "pkg-1.0.dist-info/COPYING.txt",
            "pkg-1.0.dist-info/licenses/LICENSE",
            "pkg-1.0.dist-info/licenses/NOTICE",
            "pkg/licence.md",
        )
    )


def test_license_text_without_files():
    distribution = FakeDistribution(files=["pkg/__init__.py"])

    assert (
        license_text_of(distribution, "MIT")
        == "MIT license; no license file was shipped with this package."
    )


def test_runtime_closure_excludes_dev_tools():
    names = {package.name.lower() for package in collect_python_licenses()}

    assert {"fastapi", "pillow"} <= names
    assert "hoopshelf" not in names
    assert "pytest" not in names
    assert "ruff" not in names


def test_every_runtime_package_has_a_license():
    for package in collect_python_licenses():
        assert package.license.strip() not in ("", "UNKNOWN"), package.name


@pytest.mark.parametrize(
    "content",
    ["not json", '{"name": "a"}', '[{"name": "a"}]', "[1]", '[{"name": "a", "extra": 1}]'],
)
def test_malformed_interface_licenses_are_treated_as_missing(tmp_path, content):
    read_interface_licenses.cache_clear()
    (tmp_path / "licenses.json").write_text(content, encoding="utf-8")

    assert read_interface_licenses(tmp_path) == []
