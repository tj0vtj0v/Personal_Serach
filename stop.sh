#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Stopping Pareto4Proc2 stack ==="

# ── Stop socat forward for Ollama ──
SOCAT_PID_FILE="/tmp/pareto4proc2-socat.pid"
if [ -f "$SOCAT_PID_FILE" ]; then
    echo ">>> Stopping socat (PID $(cat "$SOCAT_PID_FILE")) ..."
    kill "$(cat "$SOCAT_PID_FILE")" 2>/dev/null || true
    rm -f "$SOCAT_PID_FILE"
fi

docker compose down

echo ""
echo ">>> Cleaning up old LibreChat containers ..."
docker rm -f LibreChat chat-mongodb chat-meilisearch 2>/dev/null || true

echo ""
echo "=== Remaining Docker resources ==="
docker compose ps
