#!/usr/bin/env bash
# Sync Uptime Kuma Docker monitors with host containers.
set -euo pipefail

SERVICE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SYNC_CONTAINER_NAME="uptimekuma-sync-$$"

exec docker run --rm \
  --name "${SYNC_CONTAINER_NAME}" \
  --network=container:admin_uptimekuma \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "${SERVICE_ROOT}/storage/data:/app/data:ro" \
  -v "${SERVICE_ROOT}/sync-monitors.js:/app/sync-monitors.js:ro" \
  -e SYNC_CONTAINER_NAME="${SYNC_CONTAINER_NAME}" \
  -e SYNC_REMOVE_STALE="${SYNC_REMOVE_STALE:-false}" \
  --entrypoint node \
  louislam/uptime-kuma:2 /app/sync-monitors.js
