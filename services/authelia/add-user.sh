#!/usr/bin/env bash
# Add a user to Authelia's file backend (config/users_database.yml).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DB="${AUTHELIA_USERS_DB:-$ROOT/config/users_database.yml}"
IMAGE="authelia/authelia:4.39.28"

if [ ! -f "$DB" ]; then
  echo "Users database not found: $DB (copy config/users_database.yml.template first)" >&2
  exit 1
fi

read -rp 'Username: ' username
if [[ ! "$username" =~ ^[a-zA-Z0-9._-]+$ ]]; then
  echo "Invalid username (use letters, digits, ., _, -)" >&2
  exit 1
fi
if grep -Eq "^[[:space:]]*\"?${username}\"?:" "$DB"; then
  echo "User '$username' already exists" >&2
  exit 1
fi

read -rp 'Display name: ' displayname
read -rp 'Email: ' email
read -rsp 'Password: ' password
echo

hash="$(docker run --rm --entrypoint authelia "$IMAGE" \
  crypto hash generate argon2 --password "$password" | sed -n 's/^Digest: //p')"
[ -n "$hash" ] || { echo "Failed to generate password hash" >&2; exit 1; }

yaml_escape() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }

cat >> "$DB" <<EOF
  ${username}:
    displayname: "$(yaml_escape "$displayname")"
    password: '${hash}'
    email: "$(yaml_escape "$email")"
    groups:
      - users
EOF

if [ "$DB" = "$ROOT/config/users_database.yml" ]; then
  docker compose -f "$ROOT/docker-compose.yml" restart authelia >/dev/null
  echo "User '$username' added and Authelia restarted."
  echo "Sign in at https://auth.casalab.cloud and enroll TOTP under Settings -> Two-Factor Authentication."
else
  echo "User '$username' added to $DB"
fi
