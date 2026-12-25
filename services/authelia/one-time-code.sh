#!/usr/bin/env bash
# Print the newest Authelia one-time verification code from the filesystem notifier.
# Codes expire after ~5 minutes; trigger a new one in the portal if it expired.
set -euo pipefail

code="$(docker exec admin_authelia sh -c "grep -oE '^[A-Z0-9]{8}\$' /data/notification.txt | tail -n 1")"
if [ -z "$code" ]; then
  echo "No one-time code found. Start the verification step in https://auth.casalab.cloud first." >&2
  exit 1
fi
echo "$code"
