#!/bin/sh
set -eu

anonymous_volume_root_length=79
system_trees="/app /bin /boot /dev /etc /lib /lib32 /lib64 /libx32 /proc /run /sbin /sys /usr /var"
shared_top_level_dirs="/ /home /media /mnt /opt /root /srv /tmp"

warn() {
  echo "WARNING: $*" >&2
}

refuse() {
  echo "ERROR: $*" >&2
  exit 1
}

storage_dir_from() {
  name="$1"
  dir="$2"
  case "$dir" in
    /*) ;;
    *) refuse "$name is '$dir', but it must be an absolute path such as /data." ;;
  esac
  dir="$(realpath -m -- "$dir")"
  for shared_dir in $shared_top_level_dirs; do
    if [ "$dir" = "$shared_dir" ]; then
      refuse "$name is $dir, which holds more than Hoopshelf's files. Use a folder of its own, such as /data or /library."
    fi
  done
  for system_tree in $system_trees; do
    case "$dir" in
      "$system_tree" | "$system_tree"/*)
        refuse "$name is $dir, which is part of the container's system. Use a folder of its own, such as /data or /library."
        ;;
    esac
  done
  printf '%s\n' "$dir"
}

refuse_overlapping_storage_dirs() {
  if [ "$data_dir" = "$library_dir" ]; then
    refuse "HOOPSHELF_DATA_DIR and HOOPSHELF_LIBRARY_DIR are both $data_dir. Use two separate folders, one per volume."
  fi
  case "$library_dir" in
    "$data_dir"/*) refuse "HOOPSHELF_LIBRARY_DIR is inside HOOPSHELF_DATA_DIR ($library_dir in $data_dir). Use two separate folders, one per volume." ;;
  esac
  case "$data_dir" in
    "$library_dir"/*) refuse "HOOPSHELF_DATA_DIR is inside HOOPSHELF_LIBRARY_DIR ($data_dir in $library_dir). Use two separate folders, one per volume." ;;
  esac
}

nearest_mount_root_of() {
  awk -v dir="$1" '
    $5 == "/" || $5 == dir || index(dir, $5 "/") == 1 {
      if (length($5) >= length(mount_point)) { mount_point = $5; root = $4 }
    }
    END { if (mount_point != "/") print root }
  ' /proc/self/mountinfo 2>/dev/null
}

is_anonymous_volume_root() {
  printf '%s\n' "$1" | awk -v length_of_match="$anonymous_volume_root_length" \
    'match($0, /\/volumes\/[0-9a-f]+\/_data$/) && RLENGTH == length_of_match { found = 1 } END { exit !found }'
}

warn_unless_mapped_to_host() {
  dir="$1"
  contents="$2"
  example="$3"
  root="$(nearest_mount_root_of "$dir")"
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
  for dir in "$data_dir" "$library_dir" "$data_dir/previews" "$library_dir/.hoopshelf/incoming"; do
    [ -d "$dir" ] || continue
    # shellcheck disable=SC2016 # the probe script expands its own arguments
    if ! "$@" sh -c 'probe="$1/.hoopshelf-write-test-$$" && : >"$probe" && rm -f "$probe"' write-test "$dir" 2>/dev/null; then
      warn "User $user cannot write to $dir. $hint"
    fi
  done
}

warn_about_pattern_folders_of_other_owners() {
  uid="$1"
  gid="$2"
  count="$(find "$library_dir" -mindepth 1 -maxdepth 1 ! -name .hoopshelf ! -user "$uid" 2>/dev/null | wc -l | tr -d ' ')"
  if [ "$count" != "0" ]; then
    if [ "$count" = "1" ]; then
      noun="entry"
      verb="does"
    else
      noun="entries"
      verb="do"
    fi
    warn "$count $noun in $library_dir $verb not belong to user $uid, so the app cannot edit or delete those patterns. Run 'chown -R $uid:$gid' on the library share from the host to fix this."
  fi
}

data_dir="$(storage_dir_from HOOPSHELF_DATA_DIR "${HOOPSHELF_DATA_DIR:-/data}")"
library_dir="$(storage_dir_from HOOPSHELF_LIBRARY_DIR "${HOOPSHELF_LIBRARY_DIR:-/library}")"
refuse_overlapping_storage_dirs

warn_unless_mapped_to_host "$data_dir" "the database, previews and settings" "/mnt/user/appdata/hoopshelf on Unraid"
warn_unless_mapped_to_host "$library_dir" "the original ZIPs and pattern files" "/mnt/user/hoopshelf on Unraid"

if [ "$(id -u)" != "0" ]; then
  warn_unless_writable "$(id -u):$(id -g)" "Give this user write access to the host folder mapped there." env
  warn_about_pattern_folders_of_other_owners "$(id -u)" "$(id -g)"
  exec "$@"
fi

PUID="${PUID:-99}"
PGID="${PGID:-100}"

mkdir -p "$data_dir" "$library_dir"
chown "$PUID:$PGID" "$library_dir" || warn "Could not hand $library_dir to $PUID:$PGID."
chown -R "$PUID:$PGID" "$data_dir" || warn "Could not hand $data_dir to $PUID:$PGID."
if [ -d "$library_dir/.hoopshelf" ]; then
  chown -R "$PUID:$PGID" "$library_dir/.hoopshelf" || warn "Could not hand $library_dir/.hoopshelf to $PUID:$PGID."
fi

run_as_app_user() {
  setpriv --no-new-privs --reuid "$PUID" --regid "$PGID" --clear-groups "$@"
}

warn_unless_writable "$PUID:$PGID" "Give this user write access to the host folder mapped there, or set PUID and PGID to the owner of that folder." run_as_app_user
warn_about_pattern_folders_of_other_owners "$PUID" "$PGID"
exec setpriv --no-new-privs --reuid "$PUID" --regid "$PGID" --clear-groups "$@"
