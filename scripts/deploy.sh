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
profile_set=0
if [ "${PROFILE+x}" = "x" ]; then
  profile="$PROFILE"
  profile_set=1
else
  profile="llamacpp-models"
fi
health_url="${HEALTH_URL:-}"
search_url="${SEARCH_URL:-}"
skip_smoke="${SKIP_SMOKE:-0}"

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
      profile_set=1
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
    --skip-smoke)
      skip_smoke="1"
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

list_contains() {
  local needle="$1"
  shift
  local item
  for item in "$@"; do
    if [ "$item" = "$needle" ]; then
      return 0
    fi
  done
  return 1
}

if list_contains ".env" "${env_files[@]}" && [ ! -f .env ]; then
  cp .env.example .env
fi

if { [ "$profile" = "llamacpp-models" ] || list_contains ".env.llamacpp" "${env_files[@]}"; } && [ ! -f .env.llamacpp ]; then
  cp .env.llamacpp.example .env.llamacpp
fi

ensure_env_value() {
  local key="$1"
  local value

  if grep -Eq "^${key}=.+" .env; then
    return
  fi

  value="$(head -c 48 /dev/urandom | base64 | tr -dc 'a-zA-Z0-9' | head -c 48)"
  if grep -Eq "^${key}=" .env; then
    sed -i.bak "s|^${key}=.*|${key}=${value}|" .env
    rm -f .env.bak
  else
    printf '\n%s=%s\n' "$key" "$value" >> .env
  fi
}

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

if list_contains ".env" "${env_files[@]}" && [ -f .env ]; then
  ensure_env_value SEARXNG_SECRET
  ensure_env_value CRAWL4AI_API_KEY
fi

if [ "$profile" = "llamacpp-models" ]; then
  llamacpp_embedding="$(read_env_value_from_files LLAMACPP_EMBEDDING_MODEL "${env_files[@]}")"
  llamacpp_reranker="$(read_env_value_from_files LLAMACPP_RERANKER_MODEL "${env_files[@]}")"

  if [ -z "$llamacpp_embedding" ] || [ -z "$llamacpp_reranker" ]; then
    echo "LLAMACPP_EMBEDDING_MODEL and LLAMACPP_RERANKER_MODEL must be set in the active env files." >&2
    exit 1
  fi

  needs_download=0
  for container_path in "$llamacpp_embedding" "$llamacpp_reranker"; do
    if [[ "$container_path" == /models/* ]]; then
      local_path="models/${container_path#/models/}"
      if [ ! -f "$local_path" ]; then
        needs_download=1
      fi
    fi
  done

  if [ "$needs_download" -eq 1 ]; then
    if ! command -v thorondor >/dev/null 2>&1; then
      echo "thorondor CLI not found on PATH. Install with 'uv tool install .' or set up the project, then re-run this script." >&2
      exit 1
    fi
    thorondor --project-dir . download-models
  fi

  still_missing=0
  for container_path in "$llamacpp_embedding" "$llamacpp_reranker"; do
    if [[ "$container_path" == /models/* ]]; then
      local_path="models/${container_path#/models/}"
      if [ ! -f "$local_path" ]; then
        echo "Still missing llama.cpp GGUF model file after download: $local_path" >&2
        still_missing=1
      fi
    fi
  done
  if [ "$still_missing" -ne 0 ]; then
    exit 1
  fi
fi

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

"${compose[@]}" config >/dev/null
"${compose[@]}" build
"${compose[@]}" up -d

for attempt in $(seq 1 60); do
  health="$(curl -fsS "$health_url" || true)"
  if echo "$health" | "$PYTHON_BIN" -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get("status") == "ok" else 1)' 2>/dev/null; then
    break
  fi
  if [ "$attempt" -eq 60 ]; then
    echo "Timed out waiting for service health at $health_url" >&2
    echo "$health" >&2
    "${compose[@]}" ps
    exit 1
  fi
  sleep 2
done

if [ "$skip_smoke" != "1" ]; then
  smoke_args=()
  for env_file in "${env_files[@]}"; do
    smoke_args+=(--env-file "$env_file")
  done
  for compose_file in "${compose_files[@]}"; do
    smoke_args+=(-f "$compose_file")
  done
  if [ "$profile_set" -eq 1 ] || [ -n "$profile" ]; then
    smoke_args+=(--profile "$profile")
  fi
  smoke_args+=(--health-url "$health_url" --search-url "$search_url")
  "$ROOT_DIR/scripts/smoke.sh" "${smoke_args[@]}"
fi
