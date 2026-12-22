#!/bin/sh
set -uf
umask 077
unset THORONDOR_SEARXNG_IMAGE

DOCKER=${DOCKER:-docker}
START_TIMEOUT_S=${SEARXNG_START_TIMEOUT_S:-180}
START_POLL_S=${SEARXNG_START_POLL_S:-3}

REPOSITORY=searxng/searxng
SERVICE=searxng
SERVICE_PORT=8080
CONFIGURATION_TARGET=/etc/searxng
CANDIDATE_LABEL=thorondor.searxng-candidate
IMAGE_KEY=THORONDOR_SEARXNG_IMAGE
IMAGE_KEY_PATTERN="[[:space:]]*\\(export[[:space:]][[:space:]]*\\)\\{0,1\\}$IMAGE_KEY[[:space:]]*="
LINE_END_MARK=$(printf '\001')

UPDATED=0
KEPT=1
NOT_RUN=2
CHECK_PASSED=0
CHECK_FAILED=3
CHECK_UNDECIDED=4

usage() {
  cat >&2 <<'TEXT'
Usage: sh scripts/update-searxng.sh [options of docker compose]

Replaces the running SearXNG with the newest version when that version finds results.
Give the options that every docker compose command on your stack needs:
  --env-file FILE  -f FILE  -p PROJECT  --profile NAME  --project-directory FOLDER
Relative paths start at the folder above scripts/. Without options it uses .env,
docker-compose.yml and, when it exists, docker-compose.override.yml.

Environment:
  DOCKER                   the Docker command, for example "sudo -n docker"
  SEARXNG_START_TIMEOUT_S  longest wait until a SearXNG is healthy, 180
  SEARXNG_START_POLL_S     time between two looks at a starting candidate, 3

Exit codes:
  0  updated, or nothing to do
  1  refused the new version, or restored the previous one, which works
  2  could not run, or the restored version does not work
TEXT
  exit "$NOT_RUN"
}

quoted() {
  printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"
}

use_env_file() {
  if [ ! -r "$1" ]; then
    printf 'cannot read the env file %s\n' "$1" >&2
    exit "$NOT_RUN"
  fi
  if [ -z "$env_file" ] || grep -q "^$IMAGE_KEY_PATTERN" "$1"; then
    env_file=$1
  fi
}

add_option() {
  compose_options="$compose_options $1 $(quoted "$2")"
}

docker_command() {
  $DOCKER "$@" </dev/null
}

compose() {
  eval "set -- $compose_options \"\$@\""
  docker_command compose "$@" 2>/dev/null
}

compose_with_override() {
  compose -f "$override_file" "$@"
}

yaml_quoted() {
  printf "'%s'" "$(printf '%s' "$1" | sed "s/'/''/g; s/\\$/\$\$/g")"
}

print_override() {
  cat <<YAML
services:
  $SERVICE:
    image: $1
YAML
}

print_candidate_override() {
  print_override "$REPOSITORY@$newest"
  cat <<YAML
    volumes:
      - type: bind
        source: $(yaml_quoted "$work_folder/configuration")
        target: $CONFIGURATION_TARGET
        read_only: true
YAML
}

inspect() {
  docker_command inspect --format "$2" "$1" 2>/dev/null
}

log() {
  line="$(date -u +%Y-%m-%dT%H:%M:%SZ) $*"
  printf '%s\n' "$line"
  { printf '%s\n' "$line" >>"$log_file"; } 2>/dev/null || :
}

finish() {
  log "end result=$1 exit=$2"
  exit "$2"
}

digest_of() {
  printf '%s' "${1##*@}"
}

is_update() {
  [ -n "$1" ] || return 1
  if [ -d /proc/self ]; then
    command_line=$(tr '\0' ' ' <"/proc/$1/cmdline")
  else
    command_line=$(ps -p "$1" -o args=)
  fi 2>/dev/null
  case $command_line in
    *"${0##*/}"*) return 0 ;;
    *) return 1 ;;
  esac
}

take_lock() {
  claim=$lock_file.$$
  stale=$claim.stale
  printf '%s\n' "$$" >"$claim" || return 1
  if ! ln "$claim" "$lock_file" 2>/dev/null; then
    if ! is_update "$(cat "$lock_file" 2>/dev/null)" && mv "$lock_file" "$stale" 2>/dev/null; then
      if is_update "$(cat "$stale")"; then
        ln "$stale" "$lock_file" 2>/dev/null
      else
        ln "$claim" "$lock_file" 2>/dev/null
      fi
    fi
  fi
  rm -f "$claim" "$stale"
  [ "$(cat "$lock_file" 2>/dev/null)" = "$$" ]
}

remove_candidates() {
  for candidate in $(docker_command ps -aq --filter "label=$CANDIDATE_LABEL=$state_folder" 2>/dev/null); do
    docker_command rm -f -v "$candidate" >/dev/null 2>&1 ||
      log "candidate_remove result=failed container=$candidate"
  done
}

clean_up() {
  exit_code=$?
  trap '' HUP INT TERM
  remove_candidates
  rm -rf "$work_folder"
  rm -f "$lock_file"
  exit "$exit_code"
}

image_in() {
  sed -n "s/^$IMAGE_KEY_PATTERN//p" "$1" | tail -n 1 | tr -d '\r'
}

owner_and_mode() {
  ls -ldn "$1" | {
    read -r mode _ owner group _
    printf '%s %s %s' "$mode" "$owner" "$group"
  }
}

print_env_file_with() {
  if grep -q "^$IMAGE_KEY_PATTERN" "$env_file"; then
    tr '\r' '\001' <"$env_file" |
      sed "s|^\\($IMAGE_KEY_PATTERN\\)[^$LINE_END_MARK]*|\\1$1|" |
      tr '\001' '\r'
  else
    cat "$env_file" &&
      { [ -z "$(tail -c 1 "$env_file")" ] || printf '\n'; } &&
      printf '%s=%s\n' "$IMAGE_KEY" "$1"
  fi
}

write_image() {
  if cp -p "$env_file" "$next_env_file" &&
    [ "$(owner_and_mode "$next_env_file")" = "$(owner_and_mode "$env_file")" ] &&
    print_env_file_with "$1" >"$next_env_file" &&
    [ "$(image_in "$next_env_file")" = "$1" ] &&
    mv -f "$next_env_file" "$env_file"; then
    return 0
  fi 2>/dev/null
  rm -f "$next_env_file"
  log "env_file result=not_written"
  return 1
}

start_service() {
  if compose "$@" up -d --no-deps --wait --wait-timeout "$START_TIMEOUT_S" "$SERVICE" >/dev/null; then
    log "service_start result=ready"
  else
    log "service_start result=failed"
    return 1
  fi
}

run_check() {
  output=$(compose_with_override exec -T "$orchestrator" python -m orchestrator.discovery_check "$@")
  check_exit=$?
  printf '%s\n' "$output" | while IFS= read -r line; do
    [ -z "$line" ] || log "$line"
  done
  case $check_exit in
    "$CHECK_PASSED" | "$CHECK_FAILED" | "$CHECK_UNDECIDED") ;;
    *) log "check result=not_run exit=$check_exit" ;;
  esac
  return "$check_exit"
}

put_previous_back() {
  log "put_back digest=$(digest_of "$previous")"
  if ! write_image "$previous"; then
    start_service --env-file "$unfinished_change"
    return 1
  fi
  start_service && rm -f "$unfinished_change"
}

restore_previous() {
  trap '' HUP INT TERM
  put_previous_back
  if run_check --service && [ ! -f "$unfinished_change" ]; then
    finish restored "$KEPT"
  fi
  finish restore_failed "$NOT_RUN"
}

stop_on_signal() {
  trap '' HUP INT TERM
  log "signal result=interrupted"
  [ ! -s "$unfinished_change" ] || restore_previous
  finish interrupted "$NOT_RUN"
}

finish_interrupted_run() {
  rm -rf "$work_folder"
  rm -f "$next_env_file"
  remove_candidates
  if ! mkdir "$work_folder" || ! print_override "$REPOSITORY:latest" >"$override_file"; then
    log "work_folder result=not_created"
    finish not_run "$NOT_RUN"
  fi
  previous=
  [ ! -f "$unfinished_change" ] || previous=$(image_in "$unfinished_change")
  if [ -n "$previous" ]; then
    log "recover result=started"
    put_previous_back || finish restore_failed "$NOT_RUN"
  fi
  rm -f "$unfinished_change"
}

find_orchestrator() {
  for orchestrator in orchestrator thorondor; do
    [ -z "$(compose_with_override ps -q "$orchestrator")" ] || return 0
  done
  return 1
}

find_running_version() {
  container=$(compose_with_override ps -q "$SERVICE" | head -n 1)
  [ -n "$container" ] || return 1
  known_digests=$(docker_command image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' \
    "$(inspect "$container" '{{.Image}}')" 2>/dev/null)
  previous=$(inspect "$container" '{{.Config.Image}}')
  case $previous in
    *@sha256:*) ;;
    *) previous=$(printf '%s\n' "$known_digests" | head -n 1) ;;
  esac
  case $previous in
    *@sha256:*) ;;
    *) return 1 ;;
  esac
}

pull_newest_version() {
  if ! output=$(docker_command pull "$REPOSITORY:latest" 2>&1); then
    log "pull result=failed reason=\"$(printf '%s\n' "$output" | tail -n 1)\""
    return 1
  fi
  newest=$(printf '%s\n' "$output" | sed -n 's/^Digest: \(sha256:[0-9a-f]\{64\}\).*/\1/p' | tail -n 1)
  if [ -z "$newest" ]; then
    log "pull result=failed reason=\"no digest\""
    return 1
  fi
  log "pull result=ok newest=$newest"
}

copy_configuration() {
  source=$(inspect "$container" \
    "{{range .Mounts}}{{if eq .Destination \"$CONFIGURATION_TARGET\"}}{{.Source}}{{end}}{{end}}")
  [ -n "$source" ] &&
    mkdir "$work_folder/configuration" &&
    cp -R "$source/." "$work_folder/configuration" 2>/dev/null &&
    chmod -R a+rX "$work_folder/configuration"
}

wait_for_candidate() {
  waited_s=0
  while :; do
    state=$(inspect "$candidate" \
      '{{if and .State.Running .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}')
    case $state in
      healthy | running) return 0 ;;
      starting) [ "$waited_s" -lt "$START_TIMEOUT_S" ] || return 1 ;;
      *) return 1 ;;
    esac
    sleep "$START_POLL_S"
    waited_s=$((waited_s + START_POLL_S))
  done
}

create_candidate() {
  print_candidate_override >"$override_file" &&
    compose_with_override run -d -T --no-deps \
      --label "$CANDIDATE_LABEL=$state_folder" "$SERVICE" >/dev/null &&
    candidate=$(docker_command ps -aq --filter "label=$CANDIDATE_LABEL=$state_folder" 2>/dev/null) &&
    [ -n "$candidate" ]
}

check_newest_version() {
  if ! copy_configuration; then
    log "candidate_start result=failed state=configuration_not_copied"
    finish not_run "$NOT_RUN"
  fi
  if ! create_candidate; then
    log "candidate_start result=failed state=not_created"
    finish not_run "$NOT_RUN"
  fi
  if ! wait_for_candidate; then
    log "candidate_start result=failed state=${state:-unknown}"
    finish refused "$KEPT"
  fi
  log "candidate_start result=ready"
  candidate_host=$(inspect "$candidate" '{{.Name}}')
  run_check --searxng-url "http://${candidate_host#/}:$SERVICE_PORT"
  case $? in
    "$CHECK_PASSED") ;;
    "$CHECK_FAILED") finish refused "$KEPT" ;;
    "$CHECK_UNDECIDED") finish undecided "$NOT_RUN" ;;
    *) finish not_run "$NOT_RUN" ;;
  esac
  remove_candidates
}

change_version() {
  log "change from=$(digest_of "$previous") to=$newest"
  printf '%s=%s\n' "$IMAGE_KEY" "$previous" >"$unfinished_change" || finish not_run "$NOT_RUN"
  if ! write_image "$REPOSITORY@$newest"; then
    rm -f "$unfinished_change"
    finish not_run "$NOT_RUN"
  fi
  if start_service && run_check --service; then
    rm -f "$unfinished_change"
    finish updated "$UPDATED"
  fi
  restore_previous
}

CDPATH='' cd -- "$(dirname -- "$0")/.." || exit "$NOT_RUN"
env_file=
compose_options=
has_compose_file=
while [ $# -gt 0 ]; do
  case $1 in
    --*=*)
      option=$1
      shift
      set -- "${option%%=*}" "${option#*=}" "$@"
      ;;
    --env-file | -f | --file | -p | --project-name | --profile | --project-directory)
      [ $# -ge 2 ] || usage
      case $1 in
        --env-file) use_env_file "$2" ;;
        -f | --file) has_compose_file=yes ;;
      esac
      add_option "$1" "$2"
      shift 2
      ;;
    *) usage ;;
  esac
done
if [ -z "$env_file" ]; then
  use_env_file .env
  add_option --env-file .env
fi
if [ -z "$has_compose_file" ]; then
  add_option -f docker-compose.yml
  [ ! -f docker-compose.override.yml ] || add_option -f docker-compose.override.yml
fi
[ ! -h "$env_file" ] || env_file=$(readlink -f "$env_file")

state_folder=$(CDPATH='' cd -- "$(dirname -- "$env_file")" && pwd -P)/searxng-update
log_file=$state_folder/update.log
lock_file=$state_folder/lock
next_env_file=$state_folder/env.next
unfinished_change=$state_folder/previous.env
work_folder=$state_folder/work
override_file=$work_folder/override.yml

(umask 022 && mkdir -p "$state_folder") || exit "$NOT_RUN"
if [ ! -w "$state_folder" ]; then
  printf 'cannot write to %s\n' "$state_folder" >&2
  exit "$NOT_RUN"
fi
if ! take_lock; then
  log "start result=busy"
  exit "$NOT_RUN"
fi
trap clean_up EXIT
trap stop_on_signal HUP INT TERM
trap '' PIPE

orchestrator=
finish_interrupted_run
if ! find_running_version; then
  log "start result=no_running_searxng"
  finish not_run "$NOT_RUN"
fi
log "start running=$(digest_of "$previous")"
if ! find_orchestrator; then
  log "start result=no_running_orchestrator"
  finish not_run "$NOT_RUN"
fi
pull_newest_version || finish not_run "$NOT_RUN"
case "$previous $known_digests" in
  *"@$newest"*) finish current "$UPDATED" ;;
esac
check_newest_version
change_version
