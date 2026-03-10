#!/usr/bin/env bash
# Usage: bash scripts/deploy.sh [4070ti|jetson|vps]
# With no arg: defaults to vps (compose.yml + compose.vps.yml)
# Requires Docker Compose v2.1+ for --wait flag
set -e

TARGET="${1:-vps}"

case "$TARGET" in
  4070ti)
    export COMPOSE_FILE="compose.yml:compose.4070ti.yml"
    ;;
  jetson)
    export COMPOSE_FILE="compose.yml:compose.jetson.yml"
    ;;
  vps)
    export COMPOSE_FILE="compose.yml:compose.vps.yml"
    ;;
  *)
    echo "Unknown target: $TARGET"
    echo "Usage: bash scripts/deploy.sh [4070ti|jetson|vps]"
    exit 1
    ;;
esac

echo "Deploying PersonalSearch -- target: ${TARGET}"
echo "COMPOSE_FILE=${COMPOSE_FILE}"
docker compose up -d --build --wait
echo ""
echo "All services healthy."
echo ""
echo "First run: pull a model with:"
echo "  docker compose exec ollama ollama pull llama3.2:1b"
