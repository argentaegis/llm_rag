#!/usr/bin/env bash
# Verify Docker container configuration for RAG service.
# Run from repo root. Requires: .env, docker, curl
# Usage:
#   ./tools/verify_docker_config.sh           # check running service at localhost:8000
#   ./tools/verify_docker_config.sh --start   # start container, verify, then stop

set -e
SERVICE_URL="${SERVICE_URL:-http://localhost:8000}"
CONTAINER_NAME="rag-service-verify"

check_running() {
  echo "=== Checking service at $SERVICE_URL ==="
  if ! curl -sf "$SERVICE_URL/health" >/dev/null 2>&1; then
    echo "ERROR: Service not reachable at $SERVICE_URL. Is it running?"
    echo "  Start with: docker run -d -p 8000:8000 --env-file .env --name $CONTAINER_NAME rag-service"
    exit 1
  fi
  echo "  /health: OK"

  echo ""
  echo "=== /ready (config and backends) ==="
  TMP=$(mktemp)
  CODE=$(curl -s -o "$TMP" -w "%{http_code}" "$SERVICE_URL/ready")
  BODY=$(cat "$TMP")
  rm -f "$TMP"
  echo "$BODY" | python3 -m json.tool 2>/dev/null || echo "$BODY"
  if [ "$CODE" = "200" ]; then
    echo ""
    echo "  Status: READY (chat-capable)"
  else
    echo ""
    echo "  Status: NOT READY (HTTP $CODE). Fix checks above."
    echo ""
    echo "  Common fixes:"
    echo "  - Use: docker run -p 8000:8000 --env-file .env rag-service"
    echo "  - If aws_credentials is false: pass credentials to the container."
    echo "    Option A: Add AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY to .env"
    echo "    Option B: Mount ~/.aws: docker run -v ~/.aws:/root/.aws:ro --env-file .env ..."
    exit 1
  fi
}

if [ "$1" = "--start" ]; then
  if [ ! -f .env ]; then
    echo "ERROR: .env not found. Copy .env.example to .env and configure."
    exit 1
  fi
  echo "=== Starting container with --env-file .env ==="
  docker rm -f "$CONTAINER_NAME" 2>/dev/null || true
  docker run -d -p 8000:8000 --env-file .env --name "$CONTAINER_NAME" rag-service
  sleep 3
  check_running
  echo ""
  echo "=== Stopping container ==="
  docker stop "$CONTAINER_NAME" && docker rm "$CONTAINER_NAME"
  echo "Done."
else
  check_running
fi
