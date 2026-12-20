#!/bin/sh
set -eu

if [ "$(id -u)" != "0" ]; then
  exec "$@"
fi

PUID="${PUID:-99}"
PGID="${PGID:-100}"

mkdir -p /data /library
chown "$PUID:$PGID" /library
chown -R "$PUID:$PGID" /data

exec setpriv --no-new-privs --reuid "$PUID" --regid "$PGID" --clear-groups "$@"
