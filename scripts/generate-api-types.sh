#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

scratch_dir="$(mktemp -d)"
trap 'rm -rf "$scratch_dir"' EXIT

uv run --project "$repo_root/backend" python -m hoopshelf.api.openapi > "$scratch_dir/openapi.json"

npm --prefix "$repo_root/frontend" exec --no -- openapi-typescript "$scratch_dir/openapi.json" \
  -o "$repo_root/frontend/src/lib/api/schema.d.ts" "$@"
