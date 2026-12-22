#!/bin/sh
set -eu

data_dir="${HOOPSHELF_DATA_DIR:-/data}"
library_dir="${HOOPSHELF_LIBRARY_DIR:-/library}"
anonymous_volume_root_length=79

warn() {
  echo "WARNING: $*" >&2
}

mount_root_of() {
  awk -v dir="$1" '$5 == dir { print $4 }' /proc/self/mountinfo 2>/dev/null | tail -n 1
}

is_anonymous_volume_root() {
  printf '%s\n' "$1" | awk -v length_of_match="$anonymous_volume_root_length" \
    'match($0, /\/volumes\/[0-9a-f]+\/_data$/) && RLENGTH == length_of_match { found = 1 } END { exit !found }'
}

warn_unless_mapped_to_host() {
  dir="$1"
  contents="$2"
  example="$3"
  root="$(mount_root_of "$dir")"
  if [ -z "$root" ]; then
    warn "$dir is not a mounted volume. Hoopshelf stores $contents there, inside the container."
  elif is_anonymous_volume_root "$root"; then
    warn "$dir is an anonymous Docker volume, not a host folder. Hoopshelf stores $contents there."
  else
    return 0
  fi
  warn "They can be lost when the container is updated or recreated. Map $dir to a host folder, for example $example."
}

warn_unless_writable() {
  user="$1"
  hint="$2"
  shift 2
  for dir in "$data_dir" "$library_dir"; do
    # shellcheck disable=SC2016 # the probe script expands its own arguments
    if ! "$@" sh -c 'probe="$1/.hoopshelf-write-test-$$" && : >"$probe" && rm -f "$probe"' write-test "$dir" 2>/dev/null; then
      warn "User $user cannot write to $dir. $hint"
    fi
  done
}

warn_unless_mapped_to_host "$data_dir" "the database, previews and settings" "/mnt/user/appdata/hoopshelf on Unraid"
warn_unless_mapped_to_host "$library_dir" "the original ZIPs and pattern files" "/mnt/user/hoopshelf on Unraid"

if [ "$(id -u)" != "0" ]; then
  warn_unless_writable "$(id -u):$(id -g)" "Give this user write access to the host folder mapped there." env
  exec "$@"
fi

PUID="${PUID:-99}"
PGID="${PGID:-100}"

mkdir -p "$data_dir" "$library_dir"
chown "$PUID:$PGID" "$library_dir" || warn "Could not hand $library_dir to $PUID:$PGID."
chown -R "$PUID:$PGID" "$data_dir" || warn "Could not hand $data_dir to $PUID:$PGID."

run_as_app_user() {
  setpriv --no-new-privs --reuid "$PUID" --regid "$PGID" --clear-groups "$@"
}

warn_unless_writable "$PUID:$PGID" "Give this user write access to the host folder mapped there, or set PUID and PGID to the owner of that folder." run_as_app_user
exec setpriv --no-new-privs --reuid "$PUID" --regid "$PGID" --clear-groups "$@"
