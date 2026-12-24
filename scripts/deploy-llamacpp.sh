#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ "${PROFILE+x}" = "x" ]; then
  profile="$PROFILE"
else
  profile="llamacpp-models"
fi

if [ ! -f .env ]; then
  cp .env.example .env
fi
if [ ! -f .env.llamacpp ]; then
  cp .env.llamacpp.example .env.llamacpp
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
      exit
    }
  ' "$path"
}

llamacpp_embedding="$(read_env_value LLAMACPP_EMBEDDING_MODEL .env.llamacpp)"
llamacpp_reranker="$(read_env_value LLAMACPP_RERANKER_MODEL .env.llamacpp)"

if [ -z "$llamacpp_embedding" ] || [ -z "$llamacpp_reranker" ]; then
  echo "LLAMACPP_EMBEDDING_MODEL and LLAMACPP_RERANKER_MODEL must be set in .env.llamacpp." >&2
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

exec "$ROOT_DIR/scripts/deploy.sh" \
  -f docker-compose.yml \
  -f docker-compose.llamacpp.yml \
  --env-file .env \
  --env-file .env.llamacpp \
  --profile "$profile" \
  "$@"
