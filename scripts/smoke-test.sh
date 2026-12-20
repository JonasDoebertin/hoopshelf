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
run_id="hoopshelf-smoke-$$-$RANDOM"
data_volume="$run_id-data"
library_volume="$run_id-library"
containers=""
current_container=""

cleanup() {
  for container in $containers; do
    docker rm --force --volumes "$container" >/dev/null 2>&1 || true
  done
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

start_container() {
  current_container="$(docker run --detach \
    --publish 127.0.0.1::8080 \
    --volume "$data_volume:/data" \
    --volume "$library_volume:/library" \
    "$@" \
    "$image")"
  containers="$containers $current_container"
  local mapping
  mapping="$(docker port "$current_container" 8080/tcp 2>/dev/null | head -n 1)" ||
    fail "container exited before publishing port 8080"
  base_url="http://127.0.0.1:${mapping##*:}"
}

wait_for_health() {
  local deadline=$((SECONDS + startup_timeout_seconds))
  while ((SECONDS < deadline)); do
    if [[ "$(docker inspect --format '{{.State.Running}}' "$current_container")" != "true" ]]; then
      fail "container exited before /api/health answered"
    fi
    if health="$(curl --silent --fail "$base_url/api/health")"; then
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

process_credential() {
  local field="$1"
  docker exec "$current_container" awk -v field="$field:" '$1 == field { print $2 }' /proc/1/status
}

owner_of() {
  docker exec "$current_container" stat -c '%u:%g' "$1"
}

docker image inspect "$image" >/dev/null 2>&1 || fail "image '$image' does not exist"
docker volume create "$data_volume" >/dev/null
docker volume create "$library_volume" >/dev/null

echo "Run 1: root start with PUID=$app_uid PGID=$app_gid"
start_container --env "PUID=$app_uid" --env "PGID=$app_gid"
wait_for_health
assert_health_ok

root_page="$(curl --silent --fail "$base_url/")" || fail "GET / did not answer with success"
[[ "$root_page" == *Hoopshelf* ]] || fail "GET / does not contain 'Hoopshelf'"
pass "GET / returns HTML containing Hoopshelf"

client_route_status="$(curl --silent --output /dev/null --write-out '%{http_code}' \
  --header 'Accept: text/html' "$base_url/patterns/1")"
[[ "$client_route_status" == "200" ]] || fail "GET /patterns/1 answered $client_route_status, expected 200"
pass "GET /patterns/1 with Accept: text/html answers 200"

app_process_uid="$(process_credential Uid)"
[[ "$app_process_uid" == "$app_uid" ]] || fail "app process runs as uid '$app_process_uid', expected $app_uid"
pass "app process runs as uid $app_uid"

app_process_gid="$(process_credential Gid)"
[[ "$app_process_gid" == "$app_gid" ]] || fail "app process runs as gid '$app_process_gid', expected $app_gid"
pass "app process runs as gid $app_gid"

for folder in /data /library; do
  folder_owner="$(owner_of "$folder")"
  [[ "$folder_owner" == "$app_uid:$app_gid" ]] || fail "$folder is owned by $folder_owner, expected $app_uid:$app_gid"
  pass "$folder is owned by $app_uid:$app_gid"
done

docker rm --force "$current_container" >/dev/null

echo "Run 2: start with --user $app_uid:$app_gid"
start_container --user "$app_uid:$app_gid"
wait_for_health
assert_health_ok

echo "Smoke test passed for $image"
