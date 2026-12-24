param(
    [string[]]$ComposeFiles,
    [string[]]$EnvFiles,
    [string]$Profile,
    [string]$HealthUrl = $env:HEALTH_URL,
    [string]$SearchUrl = $env:SEARCH_URL,
    [switch]$SkipSmoke
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

if (-not $PSBoundParameters.ContainsKey("Profile")) {
    if (Test-Path Env:PROFILE) {
        $Profile = $env:PROFILE
    }
    else {
        $Profile = "llamacpp-models"
    }
}

if (-not $ComposeFiles -or $ComposeFiles.Count -eq 0) {
    if ($Profile -eq "llamacpp-models") {
        $ComposeFiles = @("docker-compose.yml", "docker-compose.llamacpp.yml")
    }
    else {
        $ComposeFiles = @("docker-compose.yml")
    }
}

if (-not $EnvFiles -or $EnvFiles.Count -eq 0) {
    if ($Profile -eq "llamacpp-models") {
        $EnvFiles = @(".env", ".env.llamacpp")
    }
    else {
        $EnvFiles = @(".env")
    }
}

if (($EnvFiles -contains ".env") -and -not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}

if ((($Profile -eq "llamacpp-models") -or ($EnvFiles -contains ".env.llamacpp")) -and -not (Test-Path ".env.llamacpp")) {
    Copy-Item ".env.llamacpp.example" ".env.llamacpp"
}

function New-SecretValue {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    }
    finally {
        $rng.Dispose()
    }
    return ([Convert]::ToBase64String($bytes) -replace "[+/=]", "")
}

function Ensure-DotEnvValue {
    param(
        [string]$Path,
        [string]$Key,
        [string]$Value
    )

    $lines = @(Get-Content $Path)
    $updated = $false
    for ($index = 0; $index -lt $lines.Count; $index++) {
        if ($lines[$index] -match "^$([regex]::Escape($Key))=(.*)$") {
            if ([string]::IsNullOrWhiteSpace($Matches[1])) {
                $lines[$index] = "$Key=$Value"
                $updated = $true
            }
            else {
                return
            }
        }
    }

    if (-not $updated) {
        $lines += "$Key=$Value"
    }

    Set-Content -Path $Path -Value $lines
}

if (($EnvFiles -contains ".env") -and (Test-Path ".env")) {
    Ensure-DotEnvValue -Path ".env" -Key "SEARXNG_SECRET" -Value (New-SecretValue)
    Ensure-DotEnvValue -Path ".env" -Key "CRAWL4AI_API_KEY" -Value (New-SecretValue)
}

function Read-DotEnv {
    param([string]$Path)

    $values = @{}
    foreach ($line in Get-Content $Path) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#")) {
            continue
        }

        $index = $trimmed.IndexOf("=")
        if ($index -le 0) {
            continue
        }

        $key = $trimmed.Substring(0, $index).Trim()
        $value = $trimmed.Substring($index + 1).Trim()
        $value = $value.Trim('"')
        $value = $value.Trim("'")
        $values[$key] = $value
    }
    return $values
}

function Read-DotEnvFiles {
    param([string[]]$Paths)

    $merged = @{}
    foreach ($path in $Paths) {
        if (-not $path) {
            continue
        }
        foreach ($entry in (Read-DotEnv $path).GetEnumerator()) {
            $merged[$entry.Key] = $entry.Value
        }
    }
    return $merged
}

function Get-RequiredDotEnvValue {
    param(
        [hashtable]$Values,
        [string]$Key,
        [string]$Path
    )

    if (-not $Values.ContainsKey($Key) -or [string]::IsNullOrWhiteSpace($Values[$Key])) {
        throw "$Key must be set explicitly in $Path."
    }

    return $Values[$Key]
}

function ConvertTo-LocalModelPath {
    param([string]$ContainerPath)

    if (-not $ContainerPath.StartsWith("/models/")) {
        return $null
    }

    $relative = $ContainerPath.Substring("/models/".Length).Replace("/", [string][System.IO.Path]::DirectorySeparatorChar)
    return Join-Path "models" $relative
}

function Ensure-LlamaCppModels {
    $envDescription = $EnvFiles -join ", "
    $llamacppValues = Read-DotEnvFiles -Paths $EnvFiles
    $embeddingModel = Get-RequiredDotEnvValue -Values $llamacppValues -Key "LLAMACPP_EMBEDDING_MODEL" -Path $envDescription
    $rerankerModel = Get-RequiredDotEnvValue -Values $llamacppValues -Key "LLAMACPP_RERANKER_MODEL" -Path $envDescription

    $modelItems = @(
        @{ Name = "LLAMACPP_EMBEDDING_MODEL"; Path = $embeddingModel },
        @{ Name = "LLAMACPP_RERANKER_MODEL"; Path = $rerankerModel }
    )

    $missing = @()
    foreach ($item in $modelItems) {
        $localPath = ConvertTo-LocalModelPath $item["Path"]
        if ($localPath -and -not (Test-Path $localPath)) {
            $missing += "$($item["Name"]) ($($item["Path"]) -> $localPath)"
        }
    }

    if ($missing.Count -gt 0) {
        Write-Host "Missing llama.cpp GGUF model file(s): $($missing -join '; '). Fetching via 'thorondor --project-dir . download-models'..."
        $thorondorCmd = Get-Command thorondor -ErrorAction SilentlyContinue
        if (-not $thorondorCmd) {
            throw "thorondor CLI not found on PATH. Install with 'uv tool install .' or set up the project, then re-run this script."
        }
        & thorondor --project-dir . download-models
        if ($LASTEXITCODE -ne 0) {
            throw "thorondor --project-dir . download-models failed with exit code $LASTEXITCODE."
        }

        $stillMissing = @()
        foreach ($item in $modelItems) {
            $localPath = ConvertTo-LocalModelPath $item["Path"]
            if ($localPath -and -not (Test-Path $localPath)) {
                $stillMissing += "$($item["Name"]) ($($item["Path"]) -> $localPath)"
            }
        }
        if ($stillMissing.Count -gt 0) {
            throw "Still missing llama.cpp GGUF model file(s) after download: $($stillMissing -join '; ')."
        }
    }
}

if ($Profile -eq "llamacpp-models") {
    Ensure-LlamaCppModels
}

function Join-OrchestratorUrl {
    param(
        [string]$HostName,
        [string]$Port,
        [string]$Path
    )

    return "http://${HostName}:${Port}${Path}"
}

if ([string]::IsNullOrWhiteSpace($HealthUrl) -or [string]::IsNullOrWhiteSpace($SearchUrl)) {
    $envDescription = $EnvFiles -join ", "
    $envValues = Read-DotEnvFiles -Paths $EnvFiles
    $orchestratorHost = Get-RequiredDotEnvValue -Values $envValues -Key "ORCHESTRATOR_HOST" -Path $envDescription
    $orchestratorPort = Get-RequiredDotEnvValue -Values $envValues -Key "ORCHESTRATOR_PORT" -Path $envDescription

    if ([string]::IsNullOrWhiteSpace($HealthUrl)) {
        $HealthUrl = Join-OrchestratorUrl -HostName $orchestratorHost -Port $orchestratorPort -Path "/health"
    }
    if ([string]::IsNullOrWhiteSpace($SearchUrl)) {
        $SearchUrl = Join-OrchestratorUrl -HostName $orchestratorHost -Port $orchestratorPort -Path "/v1/search"
    }
}

function New-ComposeArgs {
    param(
        [string[]]$Files,
        [string[]]$EnvFilePaths,
        [string]$SelectedProfile
    )

    $result = @("compose")
    foreach ($envFile in $EnvFilePaths) {
        if ($envFile) {
            $result += @("--env-file", $envFile)
        }
    }
    foreach ($file in $Files) {
        $result += @("-f", $file)
    }
    if ($SelectedProfile) {
        $result += @("--profile", $SelectedProfile)
    }
    return $result
}

$ComposeArgs = New-ComposeArgs -Files $ComposeFiles -EnvFilePaths $EnvFiles -SelectedProfile $Profile

function Invoke-DockerCompose {
    param([string[]]$Arguments)

    & docker @ComposeArgs @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose $($Arguments -join ' ') failed with exit code $LASTEXITCODE."
    }
}

Invoke-DockerCompose -Arguments @("config") | Out-Null
Invoke-DockerCompose -Arguments @("build")
Invoke-DockerCompose -Arguments @("up", "-d")

$health = $null
for ($attempt = 1; $attempt -le 60; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri $HealthUrl -Method Get
        if ($health.status -eq "ok") {
            break
        }
    }
    catch {
        $health = $null
    }

    if ($attempt -eq 60) {
        if ($null -ne $health) {
            Write-Error ($health | ConvertTo-Json -Depth 10)
        }
        & docker @ComposeArgs ps
        throw "Timed out waiting for service health at $HealthUrl"
    }

    Start-Sleep -Seconds 2
}

if ($null -eq $health) {
    throw "No health response received from $HealthUrl"
}

if ($health.status -ne "ok") {
    Write-Error ($health | ConvertTo-Json -Depth 10)
    throw "Deployment health check failed."
}

if (-not $SkipSmoke) {
    & (Join-Path $PSScriptRoot "smoke.ps1") -ComposeFiles $ComposeFiles -EnvFiles $EnvFiles -Profile $Profile -HealthUrl $HealthUrl -SearchUrl $SearchUrl
}
