#!/usr/bin/env pwsh

$SCRIPT_DIR = $PSScriptRoot
if (-not $SCRIPT_DIR) { $SCRIPT_DIR = (Get-Location).Path }
Set-Location -LiteralPath $SCRIPT_DIR

Write-Host "=== Stopping Pareto4Proc2 stack ==="
docker compose down

Write-Host ""
Write-Host ">>> Cleaning up old LibreChat containers ..."
& { docker rm -f LibreChat chat-mongodb chat-meilisearch 2>$null } 2>$null

Write-Host ""
Write-Host "=== Remaining Docker resources ==="
docker compose ps
