#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
port="${1:-8099}"

scratch_dir="$(mktemp -d)"
trap 'rm -rf "$scratch_dir"' EXIT

export HOOPSHELF_DATA_DIR="$scratch_dir/data"
export HOOPSHELF_LIBRARY_DIR="$scratch_dir/library"
export HOOPSHELF_FRONTEND_DIR="$repo_root/frontend/build"
mkdir -p "$HOOPSHELF_DATA_DIR" "$HOOPSHELF_LIBRARY_DIR"

uv run --project "$repo_root/backend" uvicorn hoopshelf.main:create_default_app \
  --factory --host 127.0.0.1 --port "$port"
