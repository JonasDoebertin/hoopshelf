#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 IMAGE" >&2
  exit 2
fi

image="$1"
app_uid=1234
app_gid=2345
startup_timeout_seconds=30
request_timeout_seconds=5
run_id="hoopshelf-smoke-$$-$RANDOM"
root_start_container="$run_id-root-start"
user_start_container="$run_id-user-start"
spelled_paths_container="$run_id-spelled-paths"
root_data_dir_container="$run_id-root-data-dir"
nested_dirs_container="$run_id-nested-dirs"
changed_ids_container="$run_id-changed-ids"
foreign_owner_container="$run_id-foreign-owner"
other_owner_container="$run_id-other-owner"
data_volume="$run_id-data"
library_volume="$run_id-library"
current_container=""

cleanup() {
  docker rm --force --volumes "$root_start_container" "$user_start_container" "$spelled_paths_container" \
    "$root_data_dir_container" "$nested_dirs_container" "$changed_ids_container" "$foreign_owner_container" "$other_owner_container" >/dev/null 2>&1 || true
  docker volume rm --force "$data_volume" "$library_volume" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  if [[ -n "$current_container" ]]; then
    echo "--- container logs ---" >&2
    docker logs "$current_container" >&2 || true
  fi
  exit 1
}

pass() {
  echo "ok: $*"
}

http_get() {
  curl --silent --max-time "$request_timeout_seconds" "$@"
}

start_container() {
  current_container="$1"
  shift
  docker run --detach --name "$current_container" \
    --publish 127.0.0.1::8080 \
    --volume "$data_volume:/data" \
    --volume "$library_volume:/library" \
    "$@" \
    "$image" >/dev/null || fail "docker run could not start $current_container"
  local mapping
  mapping="$(docker port "$current_container" 8080/tcp 2>/dev/null | head -n 1)" ||
    fail "container exited before publishing port 8080"
  base_url="http://127.0.0.1:${mapping##*:}"
}

assert_refuses_to_start() {
  current_container="$1"
  local expected_error="$2"
  shift 2
  docker run --detach --name "$current_container" \
    --volume "$data_volume:/data" \
    --volume "$library_volume:/library" \
    "$@" \
    "$image" >/dev/null || fail "docker run could not start $current_container"
  local deadline=$((SECONDS + startup_timeout_seconds))
  while [[ "$(docker inspect --format '{{.State.Running}}' "$current_container")" == "true" ]]; do
    ((SECONDS < deadline)) || fail "container kept running, expected it to refuse to start"
    sleep 1
  done
  local exit_code
  exit_code="$(docker inspect --format '{{.State.ExitCode}}' "$current_container")"
  [[ "$exit_code" != "0" ]] || fail "container exited with 0, expected a refusal"
  local logs
  logs="$(docker logs "$current_container" 2>&1)"
  [[ "$logs" == *"ERROR: $expected_error"* ]] ||
    fail "container logs do not contain 'ERROR: $expected_error'"
  pass "refuses to start with $* (exit $exit_code)"
}

wait_for_health() {
  local deadline=$((SECONDS + startup_timeout_seconds))
  while ((SECONDS < deadline)); do
    if [[ "$(docker inspect --format '{{.State.Running}}' "$current_container")" != "true" ]]; then
      fail "container exited before /api/health answered"
    fi
    if health="$(http_get --fail "$base_url/api/health")"; then
      return
    fi
    sleep 1
  done
  fail "/api/health did not answer within ${startup_timeout_seconds}s"
}

assert_health_ok() {
  [[ "$health" =~ \"status\":[[:space:]]*\"ok\" ]] || fail "/api/health answered '$health', expected status ok"
  pass "/api/health answers ok ($health)"
}

assert_no_startup_warnings() {
  local warnings
  warnings="$(docker logs "$current_container" 2>&1 | grep '^WARNING:' || true)"
  [[ -z "$warnings" ]] || fail "startup logged warnings with both volumes mounted: $warnings"
  pass "startup logs no warnings"
}

process_status_line() {
  local field="$1"
  docker exec "$current_container" \
    awk -v field="$field:" '$1 == field { $1 = ""; sub(/^ +/, ""); print }' /proc/1/status
}

owner_of() {
  docker exec "$current_container" stat -c '%u:%g' "$1"
}

docker image inspect "$image" >/dev/null 2>&1 || fail "image '$image' does not exist"
docker volume create "$data_volume" >/dev/null || fail "could not create volume $data_volume"
docker volume create "$library_volume" >/dev/null || fail "could not create volume $library_volume"

echo "Run 1: root start with PUID=$app_uid PGID=$app_gid"
start_container "$root_start_container" --env "PUID=$app_uid" --env "PGID=$app_gid"
wait_for_health
assert_health_ok
assert_no_startup_warnings

root_page="$(http_get --fail "$base_url/")" || fail "GET / did not answer with success"
[[ "$root_page" == *Hoopshelf* ]] || fail "GET / does not contain 'Hoopshelf'"
pass "GET / returns HTML containing Hoopshelf"

client_route_status="$(http_get --output /dev/null --write-out '%{http_code}' \
  --header 'Accept: text/html' "$base_url/patterns/1")" || fail "GET /patterns/1 did not answer"
[[ "$client_route_status" == "200" ]] || fail "GET /patterns/1 answered $client_route_status, expected 200"
pass "GET /patterns/1 with Accept: text/html answers 200"

expected_uids="$app_uid $app_uid $app_uid $app_uid"
app_process_uids="$(process_status_line Uid)" || fail "could not read the app process uid"
[[ "$app_process_uids" == "$expected_uids" ]] ||
  fail "app process uids (real, effective, saved, filesystem) are '$app_process_uids', expected '$expected_uids'"
pass "app process runs as uid $app_uid (real, effective, saved, filesystem)"

expected_gids="$app_gid $app_gid $app_gid $app_gid"
app_process_gids="$(process_status_line Gid)" || fail "could not read the app process gid"
[[ "$app_process_gids" == "$expected_gids" ]] ||
  fail "app process gids (real, effective, saved, filesystem) are '$app_process_gids', expected '$expected_gids'"
pass "app process runs as gid $app_gid (real, effective, saved, filesystem)"

app_process_groups="$(process_status_line Groups)" || fail "could not read the app process groups"
[[ -z "$app_process_groups" ]] || fail "app process has supplementary groups '$app_process_groups', expected none"
pass "app process has no supplementary groups"

for folder in /data /library; do
  folder_owner="$(owner_of "$folder")" || fail "could not read the owner of $folder"
  [[ "$folder_owner" == "$app_uid:$app_gid" ]] || fail "$folder is owned by $folder_owner, expected $app_uid:$app_gid"
  pass "$folder is owned by $app_uid:$app_gid"
done

assert_license_list() {
  local licenses text
  licenses="$(http_get --fail "$base_url/api/about/licenses")" ||
    fail "GET /api/about/licenses did not answer with success"
  for group in app interface; do
    LICENSES="$licenses" python3 -c '
import json, os, sys
groups = {g["id"]: g["packages"] for g in json.loads(os.environ["LICENSES"])["groups"]}
sys.exit(0 if groups.get(sys.argv[1]) else 1)' "$group" ||
      fail "the '$group' group of /api/about/licenses is empty"
  done
  [[ "$licenses" == *'@fontsource-variable/hanken-grotesk'* ]] ||
    fail "the interface licenses do not contain @fontsource-variable/hanken-grotesk"
  text="$(http_get --fail "$base_url/api/about/licenses/0")" ||
    fail "GET /api/about/licenses/0 did not answer with success"
  [[ "$text" =~ \"text\":[[:space:]]*\"MIT\ License ]] ||
    fail "the license text of Hoopshelf does not start with 'MIT License'"
  pass "license list has both groups, the interface fonts and the MIT license text"
}

assert_license_list

docker rm --force "$root_start_container" >/dev/null || fail "could not remove $root_start_container"

echo "Run 2: start with --user $app_uid:$app_gid"
start_container "$user_start_container" --user "$app_uid:$app_gid"
wait_for_health
assert_health_ok
assert_no_startup_warnings

echo "Run 3: storage folders with a trailing slash and below the mount point"
start_container "$spelled_paths_container" \
  --env "PUID=$app_uid" --env "PGID=$app_gid" \
  --env HOOPSHELF_DATA_DIR=/data/hoopshelf/ --env HOOPSHELF_LIBRARY_DIR=/library/
wait_for_health
assert_health_ok
assert_no_startup_warnings

echo "Run 4: restart on the same folders with another PUID and PGID"
new_app_uid=$((app_uid + 1))
new_app_gid=$((app_gid + 1))
docker rm --force "$spelled_paths_container" >/dev/null || fail "could not remove $spelled_paths_container"
start_container "$changed_ids_container" --env "PUID=$new_app_uid" --env "PGID=$new_app_gid"
wait_for_health
assert_health_ok
assert_no_startup_warnings
for folder in /library/.hoopshelf /library/.hoopshelf/incoming /data/previews; do
  folder_owner="$(owner_of "$folder")" || fail "could not read the owner of $folder"
  [[ "$folder_owner" == "$new_app_uid:$new_app_gid" ]] ||
    fail "$folder is owned by $folder_owner, expected $new_app_uid:$new_app_gid"
  pass "$folder is owned by $new_app_uid:$new_app_gid"
done

echo "Run 5: pattern folders owned by another user"
docker exec "$changed_ids_container" mkdir /library/pattern-of-another-owner ||
  fail "could not create a folder owned by root"
docker rm --force "$changed_ids_container" >/dev/null || fail "could not remove $changed_ids_container"
start_container "$other_owner_container" --env "PUID=$new_app_uid" --env "PGID=$new_app_gid"
wait_for_health
other_owner_logs="$(docker logs "$other_owner_container" 2>&1)"
[[ "$other_owner_logs" == *"WARNING: 1 entry in /library does not belong to user $new_app_uid"*"chown -R $new_app_uid:$new_app_gid"* ]] ||
  fail "no warning about the pattern folder of another owner"
pass "warns once about pattern folders of another owner and names the fix"
[[ "$(owner_of /library/pattern-of-another-owner)" == "0:0" ]] || fail "the pattern folder was handed over automatically"
pass "does not change the owner of pattern folders"

echo "Run 6: --user start on folders owned by another user"
docker rm --force "$other_owner_container" >/dev/null || fail "could not remove $other_owner_container"
current_container="$foreign_owner_container"
docker run --name "$foreign_owner_container" --user "$app_uid:$app_gid" \
  --volume "$data_volume:/data" --volume "$library_volume:/library" \
  --entrypoint /usr/local/bin/entrypoint.sh "$image" true >/dev/null 2>&1 || true
foreign_owner_logs="$(docker logs "$foreign_owner_container" 2>&1)"
[[ "$foreign_owner_logs" == *"WARNING: User $app_uid:$app_gid cannot write to /library/.hoopshelf/incoming"* ]] ||
  fail "no warning about the unwritable /library/.hoopshelf/incoming"
pass "warns when the app folders belong to another user"

echo "Run 7: storage folders that must not be handed to the app user"
assert_refuses_to_start "$root_data_dir_container" "HOOPSHELF_DATA_DIR is /" --env HOOPSHELF_DATA_DIR=/
assert_refuses_to_start "$nested_dirs_container" "HOOPSHELF_LIBRARY_DIR is inside HOOPSHELF_DATA_DIR" \
  --env HOOPSHELF_LIBRARY_DIR=/data/library

echo "Smoke test passed for $image"
