param()

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Python = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$RuntimeFiles = @(
    "docker-compose.yml",
    "docker-compose.llamacpp.yml",
    "docker-compose.production.yml",
    ".env.example",
    ".env.llamacpp.example",
    ".env.production.example"
)

$latestHits = @()
foreach ($file in $RuntimeFiles) {
    $path = Join-Path $Root $file
    if (Test-Path $path) {
        $latestHits += Select-String -Path $path -Pattern ":latest" -SimpleMatch
    }
}
if ($latestHits.Count -gt 0) {
    $latestHits | ForEach-Object { Write-Error "$($_.Path):$($_.LineNumber): $($_.Line)" }
    exit 1
}

$fallbackHits = @()
foreach ($file in $RuntimeFiles) {
    $path = Join-Path $Root $file
    if (Test-Path $path) {
        $fallbackHits += Select-String -Path $path -Pattern '\$\{[^}]+:-|\$\{[^}:]+-[^}]'
    }
}
if ($fallbackHits.Count -gt 0) {
    $fallbackHits | ForEach-Object { Write-Error "$($_.Path):$($_.LineNumber): $($_.Line)" }
    Write-Error "Runtime Compose configuration must not use interpolation fallback values; declare values explicitly in env files."
    exit 1
}

$composePath = Join-Path $Root "docker-compose.yml"
$inSearxng = $false
foreach ($line in Get-Content $composePath) {
    if ($line -match "^  searxng:\s*$") {
        $inSearxng = $true
        continue
    }
    if ($inSearxng -and $line -match "^  [A-Za-z0-9_-]+:\s*$") {
        $inSearxng = $false
    }
    if ($inSearxng -and $line -match "^\s+build:\s*$") {
        Write-Error "docker-compose.yml: searxng service must not use build:"
        exit 1
    }
}

$composeText = Get-Content $composePath -Raw
if ($composeText -notmatch "image:\s+unclecode/crawl4ai@sha256:") {
    Write-Error "docker-compose.yml: crawl4ai image must be pinned by digest."
    exit 1
}

$envText = Get-Content (Join-Path $Root ".env.example") -Raw
if ($envText -notmatch "(?m)^THORONDOR_SEARXNG_IMAGE=.+@sha256:") {
    Write-Error ".env.example: THORONDOR_SEARXNG_IMAGE must be pinned by digest."
    exit 1
}

$productionComposePath = Join-Path $Root "docker-compose.production.yml"
$productionBuildHits = @(Select-String -Path $productionComposePath -Pattern "^\s+build:\s*$")
if ($productionBuildHits.Count -gt 0) {
    $productionBuildHits | ForEach-Object { Write-Error "$($_.Path):$($_.LineNumber): $($_.Line)" }
    Write-Error "docker-compose.production.yml must consume published images only."
    exit 1
}

$productionEnvText = Get-Content (Join-Path $Root ".env.production.example") -Raw
if ($productionEnvText -notmatch "(?m)^THORONDOR_ORCHESTRATOR_IMAGE=ghcr\.io/feanorscodesl/thorondor-orchestrator(:|@sha256:)") {
    Write-Error ".env.production.example: THORONDOR_ORCHESTRATOR_IMAGE must point at ghcr.io/feanorscodesl/thorondor-orchestrator by tag or digest."
    exit 1
}

foreach ($imageVar in @("THORONDOR_SEARXNG_IMAGE", "THORONDOR_CRAWL4AI_IMAGE")) {
    if ($productionEnvText -notmatch "(?m)^${imageVar}=.+@sha256:") {
        Write-Error ".env.production.example: ${imageVar} must be pinned by digest."
        exit 1
    }
}

$dockerfilePath = Join-Path $Root "orchestrator/Dockerfile"
if ((Get-Content $dockerfilePath -Raw) -notmatch "(?m)^USER\s+") {
    Write-Error "orchestrator/Dockerfile: first-party image must run as a non-root user."
    exit 1
}

$dockerfileHygieneScript = @'
import shlex
import sys
from pathlib import Path

root = Path(sys.argv[1])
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
'@

& $Python -c $dockerfileHygieneScript $Root
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $Python (Join-Path $Root "scripts/check_compose_parity.py")
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $Python (Join-Path $Root "scripts/check_requirement_locks.py")
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $Python (Join-Path $Root "scripts/docs/check_knowledge_base.py")
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

if ((Get-Content (Join-Path $Root "scripts/deploy.ps1") -Raw) -notmatch '\$health\.status -eq "ok"') {
    Write-Error "scripts/deploy.ps1: deploy health polling must require local status ok."
    exit 1
}

if ((Get-Content (Join-Path $Root "scripts/deploy.sh") -Raw) -notmatch 'd\.get\("status"\) == "ok"') {
    Write-Error "scripts/deploy.sh: deploy health polling must require local status ok."
    exit 1
}

$automaticHealthScripts = @(
    "scripts/deploy.ps1",
    "scripts/deploy.sh",
    "scripts/deploy-llamacpp.ps1",
    "scripts/deploy-llamacpp.sh",
    "scripts/smoke.ps1",
    "scripts/smoke.sh"
)
foreach ($path in $automaticHealthScripts) {
    if ((Get-Content (Join-Path $Root $path) -Raw) -match "/(livez|healthz)") {
        Write-Error "$path must use only the Thorondor /health endpoint."
        exit 1
    }
}

$templatePairs = @(
    @(".env.example", "thorondor_cli/templates/env.example"),
    @(".env.llamacpp.example", "thorondor_cli/templates/env.llamacpp.example"),
    @(".env.production.example", "thorondor_cli/templates/env.production.example")
)
foreach ($pair in $templatePairs) {
    $left = Join-Path $Root $pair[0]
    $right = Join-Path $Root $pair[1]
    if ((Get-FileHash $left).Hash -ne (Get-FileHash $right).Hash) {
        Write-Error "$($pair[1]) must match $($pair[0])."
        exit 1
    }
}

$assetPairs = @(
    @("docker-compose.llamacpp.yml", "thorondor_cli/assets/docker-compose.llamacpp.yml"),
    @("searxng/settings.yml", "thorondor_cli/assets/searxng/settings.yml")
)
foreach ($pair in $assetPairs) {
    $left = Join-Path $Root $pair[0]
    $right = Join-Path $Root $pair[1]
    if ((Get-FileHash $left).Hash -ne (Get-FileHash $right).Hash) {
        Write-Error "$($pair[1]) must match $($pair[0])."
        exit 1
    }
}

if (Select-String -Path (Join-Path $Root "thorondor_cli/assets/docker-compose.yml") -Pattern "^\s+build:\s*$") {
    Write-Error "thorondor_cli/assets/docker-compose.yml must consume published images only."
    exit 1
}

$composeJson = docker compose `
    --env-file (Join-Path $Root "thorondor_cli/templates/env.example") `
    -f (Join-Path $Root "thorondor_cli/assets/docker-compose.yml") `
    config --format json
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$composeJson | & $Python (Join-Path $Root "scripts/check_compose_egress.py") --crawl-service crawl4ai --control-peer-service orchestrator --provider-service searxng
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$llamacppJson = docker compose `
    --env-file (Join-Path $Root ".env.example") `
    --env-file (Join-Path $Root ".env.llamacpp.example") `
    -f (Join-Path $Root "docker-compose.yml") `
    -f (Join-Path $Root "docker-compose.llamacpp.yml") `
    --profile llamacpp-models `
    config --format json
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$llamacppJson | & $Python (Join-Path $Root "scripts/check_compose_egress.py") --crawl-service crawl4ai --control-peer-service orchestrator --provider-service searxng
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$productionJson = docker compose `
    --env-file (Join-Path $Root ".env.example") `
    --env-file (Join-Path $Root ".env.production.example") `
    -f (Join-Path $Root "docker-compose.production.yml") `
    config --format json
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$productionJson | & $Python (Join-Path $Root "scripts/check_compose_egress.py") --crawl-service crawl4ai --control-peer-service thorondor --provider-service searxng
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$installCommand = "uv tool install --force git+https://github.com/FeanorsCodeSL/thorondor"
if ((Get-Content (Join-Path $Root "scripts/install.sh") -Raw) -notmatch [regex]::Escape($installCommand)) {
    Write-Error "scripts/install.sh must install the canonical Thorondor repository with uv tool install."
    exit 1
}
if ((Get-Content (Join-Path $Root "scripts/install.ps1") -Raw) -notmatch [regex]::Escape($installCommand)) {
    Write-Error "scripts/install.ps1 must install the canonical Thorondor repository with uv tool install."
    exit 1
}
if ((Get-Content (Join-Path $Root "scripts/install.sh") -Raw) -match "checkout") {
    Write-Error "scripts/install.sh must not require a Thorondor checkout after installation."
    exit 1
}
if ((Get-Content (Join-Path $Root "scripts/install.ps1") -Raw) -match "checkout") {
    Write-Error "scripts/install.ps1 must not require a Thorondor checkout after installation."
    exit 1
}
if (Get-Command sh -ErrorAction SilentlyContinue) {
    sh -n (Join-Path $Root "scripts/install.sh")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$overlayDir = Join-Path ([System.IO.Path]::GetTempPath()) ([System.Guid]::NewGuid().ToString())
$overlay = Join-Path $overlayDir "docker-compose.host-endpoints.yml"
try {
    New-Item -ItemType Directory -Force $overlayDir | Out-Null
    & $Python -c "import sys; from thorondor_cli.state import write_host_endpoints_overlay; write_host_endpoints_overlay(sys.argv[1], host_rewritten=True)" $overlayDir
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $localJson = docker compose --env-file (Join-Path $Root ".env.example") -f (Join-Path $Root "docker-compose.yml") -f $overlay config --format json
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $localJson | & $Python (Join-Path $Root "scripts/check_compose_egress.py") --crawl-service crawl4ai --control-peer-service orchestrator --provider-service searxng
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    if (Test-Path $overlayDir) {
        Remove-Item -Recurse -Force $overlayDir
    }
}

Write-Host "Release guard passed."
