#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Starting Pareto4Proc2 stack ==="

if [ -z "${PARETO_LLM_MODEL:-}" ]; then
  export PARETO_LLM_MODEL="$(
    python3 -c "import json; print(json.load(open('app_config.json', encoding='utf-8')).get('generation', {}).get('model', 'gemma4:e2b'))"
  )"
fi

# ── Step 1: Clean up old containers from LibreChat's own compose ──
echo ""
echo ">>> Removing old LibreChat containers (if any) ..."
docker rm -f LibreChat chat-mongodb chat-meilisearch 2>/dev/null || true

# ── Step 2: Prepare LibreChat files and directories ──
echo ""
echo ">>> Preparing LibreChat runtime files ..."
if [ ! -f LibreChat/.env ]; then
  if [ ! -f LibreChat/.env.example ]; then
    echo "ERROR: LibreChat/.env is missing and LibreChat/.env.example was not found."
    echo "       Initialize the LibreChat submodule first: git submodule update --init --recursive"
    exit 1
  fi
  cp LibreChat/.env.example LibreChat/.env
  echo "    copied LibreChat/.env.example to LibreChat/.env"
fi
mkdir -p LibreChat/data-node LibreChat/meili_data_v1.35.1 LibreChat/logs LibreChat/images LibreChat/uploads

# ── Step 3: Fix data directory permissions (old containers may have run as root) ──
echo ""
echo ">>> Fixing data directory permissions ..."
MY_UID=$(id -u)
MY_GID=$(id -g)
for dir in LibreChat/data-node LibreChat/meili_data_v1.35.1 LibreChat/logs; do
  if [ -d "$dir" ] && [ "$(stat -c '%u' "$dir" 2>/dev/null)" != "$MY_UID" ]; then
    echo "    fixing $dir ..."
    docker run --rm \
      -v "$(pwd)/$dir:/fix" \
      alpine chown -R "$MY_UID:$MY_GID" /fix 2>/dev/null || true
  fi
done

# ── Step 4: Build app images ──
echo ""
if [ "${1:-}" = "--rebuild" ]; then
  echo ">>> (forced) Building app images without cache ..."
  docker compose build --no-cache pareto-api pareto-indexer
else
  echo ">>> Building app images ..."
  docker compose build pareto-api pareto-indexer
fi

# ── Step 5: Start ALL services (including LibreChat and Ollama) ──
echo ""
echo ">>> Starting all services ..."
docker compose up -d

# ── Step 6: Wait for Ollama and install the configured model ──
echo ""
echo ">>> Waiting for Ollama and ensuring model '$PARETO_LLM_MODEL' is installed ..."
until docker compose exec -T ollama ollama list &>/dev/null; do
  sleep 2
done
if ! docker compose exec -T ollama ollama list | awk '{print $1}' | grep -Fxq "$PARETO_LLM_MODEL"; then
  docker compose exec -T ollama ollama pull "$PARETO_LLM_MODEL"
fi
echo "    Ollama is ready"

# ── Step 7: Wait for vectordb ──
echo ""
echo ">>> Waiting for vectordb to be ready ..."
until docker compose exec -T vectordb pg_isready -U myuser -d mydatabase &>/dev/null; do
  sleep 2
done
echo "    vectordb is ready"

# ── Step 8: Run ingestion pipeline ──
echo ""
echo ">>> Running ingestion + indexing pipeline ..."
docker compose run --rm pareto-api python -m ingestion.run_pipeline
echo "    pipeline complete"

# ── Show status ──
echo ""
docker compose ps

echo ""
echo "=== LibreChat UI ==="
echo "  http://localhost:${PORT:-3080}"
echo ""
echo "=== Backend API ==="
echo "  Pareto API:  http://pareto-api:8000/v1 (inside Docker network only)"
echo ""
echo "=== View logs ==="
echo "  docker compose logs -f pareto-api"
echo ""
