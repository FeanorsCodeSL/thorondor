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

runtime_files=(
  docker-compose.yml
  docker-compose.llamacpp.yml
  docker-compose.production.yml
  .env.example
  .env.llamacpp.example
  .env.production.example
)

if grep -n ':latest' "${runtime_files[@]}"; then
  echo "Runtime image configuration must not use :latest." >&2
  exit 1
fi

if grep -nE '\$\{[^}]+:-|\$\{[^}:]+-[^}]' "${runtime_files[@]}"; then
  echo "Runtime Compose configuration must not use interpolation fallback values; declare values explicitly in env files." >&2
  exit 1
fi

if awk '
  /^  searxng:[[:space:]]*$/ { in_searxng=1; next }
  in_searxng && /^  [A-Za-z0-9_-]+:[[:space:]]*$/ { in_searxng=0 }
  in_searxng && /^[[:space:]]+build:[[:space:]]*$/ { found=1 }
  END { exit found ? 0 : 1 }
' docker-compose.yml; then
  echo "docker-compose.yml: searxng service must not use build:" >&2
  exit 1
fi

if ! grep -Eq 'image:[[:space:]]+unclecode/crawl4ai@sha256:' docker-compose.yml; then
  echo "docker-compose.yml: crawl4ai image must be pinned by digest." >&2
  exit 1
fi

if ! grep -Eq '^THORONDOR_SEARXNG_IMAGE=.+@sha256:' .env.example; then
  echo ".env.example: THORONDOR_SEARXNG_IMAGE must be pinned by digest." >&2
  exit 1
fi

if grep -nE '^[[:space:]]+build:[[:space:]]*$' docker-compose.production.yml; then
  echo "docker-compose.production.yml must consume published images only." >&2
  exit 1
fi

if ! grep -Eq '^THORONDOR_ORCHESTRATOR_IMAGE=ghcr\.io/feanorscodesl/thorondor-orchestrator(:|@sha256:)' .env.production.example; then
  echo ".env.production.example: THORONDOR_ORCHESTRATOR_IMAGE must point at ghcr.io/feanorscodesl/thorondor-orchestrator by tag or digest." >&2
  exit 1
fi

for image_var in THORONDOR_SEARXNG_IMAGE THORONDOR_CRAWL4AI_IMAGE; do
  if ! grep -Eq "^${image_var}=.+@sha256:" .env.production.example; then
    echo ".env.production.example: ${image_var} must be pinned by digest." >&2
    exit 1
  fi
done

if ! grep -Eq '^USER[[:space:]]+' orchestrator/Dockerfile; then
  echo "orchestrator/Dockerfile: first-party image must run as a non-root user." >&2
  exit 1
fi

"$PYTHON_BIN" - <<'PY'
import shlex
import sys
from pathlib import Path

root = Path(".")
dockerfile_text = (root / "orchestrator/Dockerfile").read_text(encoding="utf-8")
dockerignore_lines = {
    line.strip()
    for line in (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.strip().startswith("#")
}
errors = []
for required_ignore in ("orchestrator/fakes.py", "orchestrator/tests"):
    if required_ignore not in dockerignore_lines:
        errors.append(f".dockerignore must exclude {required_ignore}")

for instruction in dockerfile_text.replace("\\\n", " ").splitlines():
    stripped = instruction.strip()
    if not stripped.startswith("COPY "):
        continue
    positional = [part for part in shlex.split(stripped)[1:] if not part.startswith("--")]
    for pattern in positional[:-1]:
        matches = sorted(root.glob(pattern))
        for source in matches:
            candidates = [source] if source.is_file() else [
                child for child in source.rglob("*") if child.is_file()
            ]
            for item in candidates:
                rel = item.relative_to(root).as_posix()
                if (
                    rel == "orchestrator/fakes.py"
                    or rel.startswith("orchestrator/tests/")
                    or rel == "orchestrator/mcp_conformance_profile.py"
                    or rel.startswith("scripts/")
                ):
                    errors.append(f"orchestrator/Dockerfile COPY includes excluded path: {rel}")

if errors:
    for error in errors:
        print(error, file=sys.stderr)
    raise SystemExit(1)
PY

"$PYTHON_BIN" scripts/check_compose_parity.py

"$PYTHON_BIN" scripts/check_requirement_locks.py

"$PYTHON_BIN" scripts/docs/check_knowledge_base.py

if ! grep -q '\$health.status -eq "ok"' scripts/deploy.ps1; then
  echo "scripts/deploy.ps1: deploy health polling must require local status ok." >&2
  exit 1
fi

if ! grep -q 'd.get("status") == "ok"' scripts/deploy.sh; then
  echo "scripts/deploy.sh: deploy health polling must require local status ok." >&2
  exit 1
fi

if grep -Eq '/(livez|healthz)' scripts/deploy.ps1 scripts/deploy.sh scripts/deploy-llamacpp.ps1 scripts/deploy-llamacpp.sh scripts/smoke.ps1 scripts/smoke.sh; then
  echo "Deploy and smoke scripts must use only the Thorondor /health endpoint." >&2
  exit 1
fi

if ! cmp -s .env.example thorondor_cli/templates/env.example; then
  echo "thorondor_cli/templates/env.example must match .env.example." >&2
  exit 1
fi

if ! cmp -s .env.llamacpp.example thorondor_cli/templates/env.llamacpp.example; then
  echo "thorondor_cli/templates/env.llamacpp.example must match .env.llamacpp.example." >&2
  exit 1
fi

if ! cmp -s .env.production.example thorondor_cli/templates/env.production.example; then
  echo "thorondor_cli/templates/env.production.example must match .env.production.example." >&2
  exit 1
fi

asset_pairs=(
  'docker-compose.llamacpp.yml thorondor_cli/assets/docker-compose.llamacpp.yml'
  'searxng/settings.yml thorondor_cli/assets/searxng/settings.yml'
)

for pair in "${asset_pairs[@]}"; do
  read -r source target <<< "$pair"
  if ! cmp -s "$source" "$target"; then
    echo "$target must match $source." >&2
    exit 1
  fi
done

if grep -nE '^[[:space:]]+build:[[:space:]]*$' thorondor_cli/assets/docker-compose.yml; then
  echo "thorondor_cli/assets/docker-compose.yml must consume published images only." >&2
  exit 1
fi

docker compose \
  --env-file thorondor_cli/templates/env.example \
  -f thorondor_cli/assets/docker-compose.yml \
  config --format json \
  | "$PYTHON_BIN" scripts/check_compose_egress.py \
      --crawl-service crawl4ai \
      --control-peer-service orchestrator \
      --provider-service searxng

docker compose \
  --env-file .env.example \
  --env-file .env.llamacpp.example \
  -f docker-compose.yml \
  -f docker-compose.llamacpp.yml \
  --profile llamacpp-models \
  config --format json \
  | "$PYTHON_BIN" scripts/check_compose_egress.py \
      --crawl-service crawl4ai \
      --control-peer-service orchestrator \
      --provider-service searxng

docker compose \
  --env-file .env.example \
  --env-file .env.production.example \
  -f docker-compose.production.yml \
  config --format json \
  | "$PYTHON_BIN" scripts/check_compose_egress.py \
      --crawl-service crawl4ai \
      --control-peer-service thorondor \
      --provider-service searxng

if ! grep -q 'uv tool install --force git+https://github.com/FeanorsCodeSL/thorondor' scripts/install.sh; then
  echo "scripts/install.sh must install the canonical Thorondor repository with uv tool install." >&2
  exit 1
fi

if ! grep -q 'uv tool install --force git+https://github.com/FeanorsCodeSL/thorondor' scripts/install.ps1; then
  echo "scripts/install.ps1 must install the canonical Thorondor repository with uv tool install." >&2
  exit 1
fi

if grep -iq 'checkout' scripts/install.sh scripts/install.ps1; then
  echo "Install scripts must not require a Thorondor checkout after installation." >&2
  exit 1
fi

sh -n scripts/install.sh

overlay_dir="$(mktemp -d)"
cleanup_overlay() {
  rm -rf "$overlay_dir"
}
trap cleanup_overlay EXIT
if command -v cygpath >/dev/null 2>&1; then
  overlay_dir_native="$(cygpath -w "$overlay_dir")"
else
  overlay_dir_native="$overlay_dir"
fi
overlay="$overlay_dir_native/docker-compose.host-endpoints.yml"
"$PYTHON_BIN" - "$overlay_dir_native" <<'PY'
import sys
from thorondor_cli.state import write_host_endpoints_overlay

write_host_endpoints_overlay(sys.argv[1], host_rewritten=True)
PY
docker compose --env-file .env.example -f docker-compose.yml -f "$overlay" config --format json \
  | "$PYTHON_BIN" scripts/check_compose_egress.py \
      --crawl-service crawl4ai \
      --control-peer-service orchestrator \
      --provider-service searxng

echo "Release guard passed."
