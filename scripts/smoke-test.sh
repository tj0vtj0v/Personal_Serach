#!/usr/bin/env bash
# Smoke tests for Phase 2: Docker Foundation
# Run after: docker compose up -d
# Usage: bash scripts/smoke-test.sh

set -e

PASS=0
FAIL=0

check() {
  local desc="$1"
  shift
  if "$@" > /dev/null 2>&1; then
    echo "  PASS: $desc"
    PASS=$((PASS + 1))
  else
    echo "  FAIL: $desc"
    FAIL=$((FAIL + 1))
  fi
}

echo ""
echo "=== PersonalSearch Docker Smoke Tests ==="
echo ""

echo "--- Container status ---"
check "backend running" docker compose ps backend --status running
check "frontend running" docker compose ps frontend --status running
check "qdrant running" docker compose ps qdrant --status running
check "ollama running" docker compose ps ollama --status running

echo ""
echo "--- Health checks ---"
check "backend healthy" bash -c "docker compose ps backend | grep -q '(healthy)'"
check "qdrant healthy" bash -c "docker compose ps qdrant | grep -q '(healthy)'"
check "ollama healthy" bash -c "docker compose ps ollama | grep -q '(healthy)'"
check "frontend healthy" bash -c "docker compose ps frontend | grep -q '(healthy)'"

echo ""
echo "--- Network connectivity ---"
check "backend reaches qdrant" docker compose exec backend python -c "import urllib.request; urllib.request.urlopen('http://qdrant:6333/healthz')"
check "backend reaches ollama" docker compose exec backend python -c "import urllib.request; urllib.request.urlopen('http://ollama:11434/api/version')"

echo ""
echo "--- Service responses ---"
check "backend /api/health returns 200" docker compose exec backend python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
check "frontend serves HTTP 200" docker compose exec frontend wget --no-verbose --tries=1 --spider http://localhost:3000

echo ""
echo "=================================="
echo "Results: $PASS passed, $FAIL failed"
echo ""

if [ "$FAIL" -gt 0 ]; then
  exit 1
fi
