#!/usr/bin/env bash
# Append AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY to .env from local aws configure.
# Run from repo root. Creates .env from .env.example if missing.
# Usage: ./tools/export_aws_to_env.sh

set -e
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="$REPO_ROOT/.env"

if [ ! -f "$ENV_FILE" ]; then
  [ -f "$REPO_ROOT/.env.example" ] && cp "$REPO_ROOT/.env.example" "$ENV_FILE"
fi

add_if_missing() {
  local key="$1"
  local val="$2"
  if grep -q "^${key}=" "$ENV_FILE" 2>/dev/null; then
    echo "  $key already in .env"
  else
    echo "${key}=${val}" >> "$ENV_FILE"
    echo "  Added $key to .env"
  fi
}

echo "Exporting AWS credentials to .env..."
AKID=$(aws configure get aws_access_key_id 2>/dev/null || echo "$AWS_ACCESS_KEY_ID")
ASECRET=$(aws configure get aws_secret_access_key 2>/dev/null || echo "$AWS_SECRET_ACCESS_KEY")

if [ -z "$AKID" ] || [ -z "$ASECRET" ]; then
  echo "ERROR: Could not get credentials. Run 'aws configure' or set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY."
  exit 1
fi

add_if_missing "AWS_ACCESS_KEY_ID" "$AKID"
add_if_missing "AWS_SECRET_ACCESS_KEY" "$ASECRET"
echo "Done."
