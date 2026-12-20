#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

export HOOPSHELF_DATA_DIR="$repo_root/.dev/data"
export HOOPSHELF_LIBRARY_DIR="$repo_root/.dev/library"
mkdir -p "$HOOPSHELF_DATA_DIR" "$HOOPSHELF_LIBRARY_DIR"

exec uv run --project "$repo_root/backend" uvicorn hoopshelf.main:create_default_app \
  --factory --reload --host 127.0.0.1 --port 8000
