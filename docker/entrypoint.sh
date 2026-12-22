#!/bin/sh
set -eu

data_dir="${HOOPSHELF_DATA_DIR:-/data}"
library_dir="${HOOPSHELF_LIBRARY_DIR:-/library}"

if [ "$(id -u)" != "0" ]; then
  exec "$@"
fi

PUID="${PUID:-99}"
PGID="${PGID:-100}"

mkdir -p "$data_dir" "$library_dir"
chown "$PUID:$PGID" "$library_dir"
chown -R "$PUID:$PGID" "$data_dir"

exec setpriv --no-new-privs --reuid "$PUID" --regid "$PGID" --clear-groups "$@"
