#!/usr/bin/env pwsh

$SCRIPT_DIR = $PSScriptRoot
if (-not $SCRIPT_DIR) { $SCRIPT_DIR = (Get-Location).Path }
Set-Location -LiteralPath $SCRIPT_DIR

$ComposeArgs = @("compose", "-f", "docker-compose.offline.yml")

Write-Host "=== Starting Pareto4Proc2 stack (offline) ==="

if (-not $env:PARETO_LLM_MODEL) {
    $appConfig = Get-Content -Raw -LiteralPath "app_config.json" | ConvertFrom-Json
    if ($appConfig.generation.model) {
        $env:PARETO_LLM_MODEL = $appConfig.generation.model
    } else {
        $env:PARETO_LLM_MODEL = "gemma4:e2b"
    }
}

# Step 1: Clean up old containers from LibreChat's own compose
Write-Host ""
Write-Host ">>> Removing old LibreChat containers (if any) ..."
& { docker rm -f LibreChat chat-mongodb chat-meilisearch 2>$null } 2>$null

# Step 2: Prepare LibreChat files and directories
Write-Host ""
Write-Host ">>> Preparing LibreChat runtime files ..."
if (-not (Test-Path -LiteralPath "LibreChat/.env")) {
    if (-not (Test-Path -LiteralPath "LibreChat/.env.example")) {
        throw "LibreChat/.env is missing and LibreChat/.env.example was not found. Initialize the LibreChat submodule first: git submodule update --init --recursive"
    }
    Copy-Item -LiteralPath "LibreChat/.env.example" -Destination "LibreChat/.env"
    Write-Host "    copied LibreChat/.env.example to LibreChat/.env"
}
@("LibreChat/data-node", "LibreChat/meili_data_v1.35.1", "LibreChat/logs", "LibreChat/images", "LibreChat/uploads") |
    ForEach-Object { New-Item -ItemType Directory -Force -Path $_ | Out-Null }

# Step 3: Fix data directory permissions (Linux-only via stat/chown; skip on Windows)
Write-Host ""
Write-Host ">>> Checking data directories ..."
$dataDirs = @("LibreChat/data-node", "LibreChat/meili_data_v1.35.1", "LibreChat/logs")
foreach ($dir in $dataDirs) {
    if (Test-Path -LiteralPath $dir) {
        Write-Host "    $dir exists (ownership fix skipped on Windows)"
    }
}

# Step 4: Build app images
Write-Host ""
$rebuild = $args -contains "--rebuild"
if ($rebuild) {
    Write-Host ">>> (forced) Building app images without cache ..."
    docker @ComposeArgs build --no-cache pareto-api pareto-indexer
    if ($LASTEXITCODE -ne 0) { throw "Build failed" }
} else {
    Write-Host ">>> Building app images ..."
    docker @ComposeArgs build pareto-api pareto-indexer
    if ($LASTEXITCODE -ne 0) { throw "Build failed" }
}

# Step 5: Start only the core services needed to verify local state
Write-Host ""
Write-Host ">>> Starting core services with offline compose ..."
docker @ComposeArgs up -d --remove-orphans ollama vectordb mongodb meilisearch rag_api
if ($LASTEXITCODE -ne 0) { throw "docker compose up failed" }

# Step 6: Wait for Ollama and verify the configured model exists locally
Write-Host ""
Write-Host ">>> Waiting for Ollama and checking local model '$env:PARETO_LLM_MODEL' ..."
do {
    Start-Sleep -Seconds 2
    & { docker @ComposeArgs exec -T ollama ollama list 2>$null } 2>$null
} while ($LASTEXITCODE -ne 0)

$models = docker @ComposeArgs exec -T ollama ollama list
if ($LASTEXITCODE -ne 0) { throw "Ollama model list failed" }
$modelNames = $models | ForEach-Object { ($_ -split '\s+')[0] }
if (-not ($modelNames -contains $env:PARETO_LLM_MODEL)) {
    throw "Ollama model '$env:PARETO_LLM_MODEL' is not installed locally. Offline startup will not pull models. Run .\start.ps1 once with network access, or install the model into the Compose Ollama volume before retrying."
}
Write-Host "    Ollama is ready; model is already installed"

# Step 7: Start all services without ollama-pull
Write-Host ""
Write-Host ">>> Starting all services without ollama-pull ..."
docker @ComposeArgs up -d --remove-orphans
if ($LASTEXITCODE -ne 0) { throw "docker compose up failed" }

# Step 8: Wait for vectordb
Write-Host ""
Write-Host ">>> Waiting for vectordb to be ready ..."
do {
    Start-Sleep -Seconds 2
    & { docker @ComposeArgs exec -T vectordb pg_isready -U myuser -d mydatabase 2>$null } 2>$null
} while ($LASTEXITCODE -ne 0)
Write-Host "    vectordb is ready"

# Step 9: Run ingestion pipeline
Write-Host ""
Write-Host ">>> Running ingestion + indexing pipeline ..."
docker @ComposeArgs run --rm pareto-api python -m ingestion.run_pipeline
if ($LASTEXITCODE -ne 0) { throw "Pipeline failed" }
Write-Host "    pipeline complete"

# Show status
Write-Host ""
docker @ComposeArgs ps

$port = if ($env:PORT) { $env:PORT } else { "3080" }

Write-Host ""
Write-Host "=== LibreChat UI ==="
Write-Host "  http://localhost:$port"
Write-Host ""
Write-Host "=== Backend API ==="
Write-Host "  Pareto API:  http://pareto-api:8000/v1 (inside Docker network only)"
Write-Host ""
Write-Host "=== View logs ==="
Write-Host "  docker compose -f docker-compose.offline.yml logs -f pareto-api"
Write-Host ""
