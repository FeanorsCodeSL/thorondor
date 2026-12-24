#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ -n "${PYTHON:-}" ]; then
  PYTHON_BIN="$PYTHON"
elif command -v python3 >/dev/null 2>&1 && python3 -c 'import sys' >/dev/null 2>&1; then
  PYTHON_BIN="python3"
else
  PYTHON_BIN="python"
fi

compose_files=()
env_files=()
if [ "${PROFILE+x}" = "x" ]; then
  profile="$PROFILE"
else
  profile="llamacpp-models"
fi
health_url="${HEALTH_URL:-}"
search_url="${SEARCH_URL:-}"
investigation="${INVESTIGATION:-false}"

while [ "$#" -gt 0 ]; do
  case "$1" in
    -f|--compose-file)
      compose_files+=("$2")
      shift 2
      ;;
    --env-file)
      env_files+=("$2")
      shift 2
      ;;
    --profile)
      profile="$2"
      shift 2
      ;;
    --health-url)
      health_url="$2"
      shift 2
      ;;
    --search-url)
      search_url="$2"
      shift 2
      ;;
    --investigation)
      investigation="true"
      shift
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 2
      ;;
  esac
done

if [ "${#compose_files[@]}" -eq 0 ]; then
  if [ -n "${COMPOSE_FILE:-}" ]; then
    compose_files=("$COMPOSE_FILE")
  elif [ "$profile" = "llamacpp-models" ]; then
    compose_files=("docker-compose.yml" "docker-compose.llamacpp.yml")
  else
    compose_files=("docker-compose.yml")
  fi
fi

if [ "${#env_files[@]}" -eq 0 ]; then
  if [ -n "${ENV_FILE:-}" ]; then
    env_files=("$ENV_FILE")
  elif [ "$profile" = "llamacpp-models" ]; then
    env_files=(".env" ".env.llamacpp")
  else
    env_files=(".env")
  fi
fi

read_env_value() {
  local key="$1"
  local path="$2"
  awk -F= -v k="$key" '
    $1 == k {
      sub(/^[^=]*=/, "", $0)
      sub(/\r$/, "", $0)
      gsub(/^[[:space:]]+|[[:space:]]+$/, "", $0)
      gsub(/^["'\'']|["'\'']$/, "", $0)
      print
      found = 1
      exit
    }
    END { exit(found ? 0 : 1) }
  ' "$path"
}

read_env_value_from_files() {
  local key="$1"
  shift
  local resolved=""
  local path value
  for path in "$@"; do
    if [ ! -f "$path" ]; then
      echo "Env file not found: $path" >&2
      exit 1
    fi
    if value="$(read_env_value "$key" "$path")"; then
      resolved="$value"
    fi
  done
  printf '%s\n' "$resolved"
}

if [ -z "$health_url" ] || [ -z "$search_url" ]; then
  orchestrator_host="$(read_env_value_from_files ORCHESTRATOR_HOST "${env_files[@]}")"
  orchestrator_port="$(read_env_value_from_files ORCHESTRATOR_PORT "${env_files[@]}")"
  if [ -z "$orchestrator_host" ] || [ -z "$orchestrator_port" ]; then
    echo "ORCHESTRATOR_HOST and ORCHESTRATOR_PORT must be set explicitly in the active env files." >&2
    exit 1
  fi
  if [ -z "$health_url" ]; then
    health_url="http://${orchestrator_host}:${orchestrator_port}/health"
  fi
  if [ -z "$search_url" ]; then
    search_url="http://${orchestrator_host}:${orchestrator_port}/v1/search"
  fi
fi

compose=(docker compose)
for env_file in "${env_files[@]}"; do
  compose+=(--env-file "$env_file")
done
for compose_file in "${compose_files[@]}"; do
  compose+=(-f "$compose_file")
done
if [ -n "$profile" ]; then
  compose+=(--profile "$profile")
fi

"${compose[@]}" up -d

for attempt in $(seq 1 90); do
  health="$(curl -fsS "$health_url" || true)"
  if echo "$health" | "$PYTHON_BIN" -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get("status") == "ok" else 1)' 2>/dev/null; then
    break
  fi
  if [ "$attempt" -eq 90 ]; then
    echo "Timed out waiting for service health at $health_url" >&2
    echo "$health" >&2
    "${compose[@]}" ps
    exit 1
  fi
  sleep 2
done

run_search_smoke() {
  local body="$1"
  local require_prefilter="${2:-false}"
  local expected_text="${3:-}"
  echo "REQUEST_JSON:"
  echo "$body"
  response="$(curl -fsS "$search_url" -H 'content-type: application/json' -d "$body")"
  echo "RESPONSE_JSON:"
  echo "$response"

  RESPONSE="$response" BODY="$body" REQUIRE_PREFILTER="$require_prefilter" INVESTIGATION="$investigation" EXPECTED_TEXT="$expected_text" "$PYTHON_BIN" -c '
import json
import os

body = json.loads(os.environ["RESPONSE"])
request = json.loads(os.environ["BODY"])
assert body.get("passages"), "expected non-empty passages"
assert isinstance(body.get("citations"), list), "expected citations array"
stats = body.get("stats", {})
assert stats.get("reranked") is True, "expected reranked=true"
assert stats.get("tokens_returned", 0) <= request["token_budget"], "token budget exceeded"
expected = os.environ["EXPECTED_TEXT"]
if expected:
    searchable = "\n".join(
        [passage.get("text", "") for passage in body.get("passages", [])]
        + ["{} {}".format(citation.get("title", ""), citation.get("url", "")) for citation in body.get("citations", [])]
    )
    assert expected.lower() in searchable.lower(), f"expected response to contain {expected!r}"
if os.environ["REQUIRE_PREFILTER"] == "true" and stats.get("chunks_produced", 0) > 50:
    assert stats.get("chunks_sent_to_reranker", 0) < stats.get("chunks_produced", 0), "expected prefilter to reduce broad chunk set"
if os.environ["INVESTIGATION"] == "true":
    assert stats.get("url_diagnostics"), "expected URL diagnostics in investigation mode"
'
}

if [ "$investigation" = "true" ]; then
  run_search_smoke '{"query":"Where was J. Robert Oppenheimer born?","search_profile":"research","token_budget":5000,"max_urls":8,"max_passages":8,"include_raw_markdown":false}' false Oppenheimer
  run_search_smoke '{"query":"J. Robert Oppenheimer Manhattan Project early life education security hearing","search_profile":"research","token_budget":8000,"max_urls":12,"max_passages":12,"include_raw_markdown":false}' true Oppenheimer
else
  run_search_smoke '{"query":"what changed in the EU AI Act timeline in 2025","token_budget":4000}' false "AI Act"
fi
