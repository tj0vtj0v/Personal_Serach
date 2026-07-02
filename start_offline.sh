#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

COMPOSE=(docker compose -f docker-compose.offline.yml)

echo "=== Starting Pareto4Proc2 stack (offline) ==="

if [ -z "${PARETO_LLM_MODEL:-}" ]; then
  export PARETO_LLM_MODEL="$(
    python3 -c "import json; print(json.load(open('app_config.json', encoding='utf-8')).get('generation', {}).get('model', 'gemma4:e2b'))"
  )"
fi

# Step 1: Clean up old containers from LibreChat's own compose
echo ""
echo ">>> Removing old LibreChat containers (if any) ..."
docker rm -f LibreChat chat-mongodb chat-meilisearch 2>/dev/null || true

# Step 2: Prepare LibreChat files and directories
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

# Step 3: Fix data directory permissions (old containers may have run as root)
echo ""
echo ">>> Fixing data directory permissions ..."
MY_UID=$(id -u)
MY_GID=$(id -g)
for dir in LibreChat/data-node LibreChat/meili_data_v1.35.1 LibreChat/logs; do
  if [ -d "$dir" ] && [ "$(stat -c '%u' "$dir" 2>/dev/null)" != "$MY_UID" ]; then
    if docker image inspect alpine >/dev/null 2>&1; then
      echo "    fixing $dir ..."
      docker run --rm \
        -v "$(pwd)/$dir:/fix" \
        alpine chown -R "$MY_UID:$MY_GID" /fix 2>/dev/null || true
    else
      echo "    skipping ownership fix for $dir (alpine image is not available locally)"
    fi
  fi
done

# Step 4: Build app images
echo ""
if [ "${1:-}" = "--rebuild" ]; then
  echo ">>> (forced) Building app images without cache ..."
  "${COMPOSE[@]}" build --no-cache pareto-api pareto-indexer
else
  echo ">>> Building app images ..."
  "${COMPOSE[@]}" build pareto-api pareto-indexer
fi

# Step 5: Start only the core services needed to verify local state
echo ""
echo ">>> Starting core services with offline compose ..."
"${COMPOSE[@]}" up -d --remove-orphans ollama vectordb mongodb meilisearch rag_api

# Step 6: Wait for Ollama and verify the configured model exists locally
echo ""
echo ">>> Waiting for Ollama and checking local model '$PARETO_LLM_MODEL' ..."
until "${COMPOSE[@]}" exec -T ollama ollama list &>/dev/null; do
  sleep 2
done
if ! "${COMPOSE[@]}" exec -T ollama ollama list | awk '{print $1}' | grep -Fxq "$PARETO_LLM_MODEL"; then
  echo "ERROR: Ollama model '$PARETO_LLM_MODEL' is not installed locally."
  echo "       Offline startup will not pull models. Run ./start.sh once with network access,"
  echo "       or install the model into the Compose Ollama volume before retrying."
  exit 1
fi
echo "    Ollama is ready; model is already installed"

# Step 7: Start all services without ollama-pull
echo ""
echo ">>> Starting all services without ollama-pull ..."
"${COMPOSE[@]}" up -d --remove-orphans

# Step 8: Wait for vectordb
echo ""
echo ">>> Waiting for vectordb to be ready ..."
until "${COMPOSE[@]}" exec -T vectordb pg_isready -U myuser -d mydatabase &>/dev/null; do
  sleep 2
done
echo "    vectordb is ready"

# Step 9: Run ingestion pipeline
echo ""
echo ">>> Running ingestion + indexing pipeline ..."
"${COMPOSE[@]}" run --rm pareto-api python -m ingestion.run_pipeline
echo "    pipeline complete"

# Show status
echo ""
"${COMPOSE[@]}" ps

echo ""
echo "=== LibreChat UI ==="
echo "  http://localhost:${PORT:-3080}"
echo ""
echo "=== Backend API ==="
echo "  Pareto API:  http://pareto-api:8000/v1 (inside Docker network only)"
echo ""
echo "=== View logs ==="
echo "  docker compose -f docker-compose.offline.yml logs -f pareto-api"
echo ""
