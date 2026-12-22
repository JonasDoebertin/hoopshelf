#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

python3 -I - "$repo_root" <<'PY'
import re
import struct
import sys
import textwrap
import xml.etree.ElementTree as ElementTree
from pathlib import Path

IMAGE = "ghcr.io/jonasdoebertin/hoopshelf"
ICON_SIZE = 512
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

repo_root = Path(sys.argv[1])
compose_file = repo_root / "docker-compose.yml"
self_hosting_guide = repo_root / "docs" / "self-hosting.md"
template_file = repo_root / "docker" / "unraid" / "hoopshelf.xml"
icon_file = repo_root / "docker" / "unraid" / "hoopshelf.png"
problems: list[str] = []


def names_image(reference: str) -> bool:
    return re.fullmatch(rf"{re.escape(IMAGE)}(:[\w.-]+)?", reference.strip()) is not None


def check_compose() -> None:
    if not compose_file.is_file():
        problems.append(f"{compose_file.name} is missing")
        return
    images = re.findall(r"^\s*image:\s*[\"']?([^\s\"']+)", compose_file.read_text(), re.MULTILINE)
    if not any(names_image(image) for image in images):
        problems.append(f"{compose_file.name} does not use the image {IMAGE}")
    check_compose_copy_in_guide()


def check_compose_copy_in_guide() -> None:
    relative_path = self_hosting_guide.relative_to(repo_root)
    blocks = re.findall(r"^[ \t]*```yaml\n(.*?)^[ \t]*```", self_hosting_guide.read_text(), re.MULTILINE | re.DOTALL)
    if not blocks:
        problems.append(f"{relative_path} has no YAML block with the compose file")
    elif textwrap.dedent(blocks[0]).strip() != compose_file.read_text().strip():
        problems.append(f"the first YAML block in {relative_path} differs from {compose_file.name}")


def check_template() -> None:
    relative_path = template_file.relative_to(repo_root)
    if not template_file.is_file():
        problems.append(f"{relative_path} is missing")
        return
    try:
        container = ElementTree.parse(template_file).getroot()
    except ElementTree.ParseError as error:
        problems.append(f"{relative_path} is not valid XML: {error}")
        return
    if container.tag != "Container":
        problems.append(f"{relative_path} has the root element <{container.tag}>, expected <Container>")
        return

    if not names_image(container.findtext("Repository", "")):
        problems.append(f"{relative_path} does not use the image {IMAGE}")
    for tag, file in (("TemplateURL", template_file), ("Icon", icon_file)):
        if not container.findtext(tag, "").endswith("/" + file.relative_to(repo_root).as_posix()):
            problems.append(f"<{tag}> in {relative_path} does not point to {file.relative_to(repo_root)}")

    targets_by_type: dict[str, set[str]] = {}
    for config in container.iter("Config"):
        targets_by_type.setdefault(config.get("Type", ""), set()).add(config.get("Target", ""))
    expected = {
        "Port": ["8080"],
        "Path": ["/data", "/library"],
        "Variable": ["PUID", "PGID", "HOOPSHELF_PASSWORD"],
    }
    for config_type, targets in expected.items():
        for target in targets:
            if target not in targets_by_type.get(config_type, set()):
                problems.append(f"{relative_path} has no {config_type} entry for {target}")


def check_icon() -> None:
    relative_path = icon_file.relative_to(repo_root)
    if not icon_file.is_file():
        problems.append(f"{relative_path} is missing")
        return
    header = icon_file.read_bytes()[:24]
    if not header.startswith(PNG_SIGNATURE):
        problems.append(f"{relative_path} is not a PNG file")
        return
    width, height = struct.unpack(">II", header[16:24])
    if (width, height) != (ICON_SIZE, ICON_SIZE):
        problems.append(f"{relative_path} is {width}x{height} px, expected {ICON_SIZE}x{ICON_SIZE}")


check_compose()
check_template()
check_icon()

for problem in problems:
    print(f"FAIL: {problem}", file=sys.stderr)
if problems:
    sys.exit(1)
print("Release files are consistent.")
PY
