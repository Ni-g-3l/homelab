# Homelab - Authelia

Single Sign-On and two-factor authentication provider backing Caddy's `forward_auth`. Image: `authelia/authelia:4.39.28` with `redis:7-alpine` for sessions.

## How it works

Caddy imports the `authelia` (public) or `authelia_private` (LAN/VPN) snippet from [Caddyfile](../caddy/Caddyfile) on protected sites and forwards authorization requests to `authelia:9091/api/authz/forward-auth`. Authelia decides the required factor using [config/configuration.yml](config/configuration.yml) and Caddy copies `Remote-User`, `Remote-Groups`, `Remote-Email` and `Remote-Name` to the upstream.

| Policy | Domains |
|---|---|
| `one_factor` (default) | every domain behind forward-auth (password-only SSO until SMTP/TOTP is configured) |
| `one_factor` + `group:admins` | `users.lan.casalab.cloud` (user-management UI, LAN/VPN only) |
| `bypass` | `auth.casalab.cloud`, `auth.lan.casalab.cloud` (portal itself — avoids a redirect loop) |

Verification/reset codes currently go to the local filesystem notifier (`services/authelia/storage/notification.txt`, readable via `task authelia-code`). To re-enable 2FA, set `default_policy: two_factor` in `configuration.yml` after enrolling TOTP; to email codes instead, configure `notifier.smtp` (no SMTP server is configured in this homelab).

Currently protected: Heimdall, Memos, Fusion (RSS/reader), Beszel, Uptime Kuma, LazyBackup, Navidrome and the Caddy dashboard. The portal, Home Assistant and JDownloader are intentionally not behind forward-auth; Jellyfin, Memos and Beszel additionally use Authelia as an OIDC provider for app-level SSO.

Sessions use a cookie scoped to `.casalab.cloud` (4h inactivity, 1d expiration) stored in a password-protected Redis instance; user data, TOTP secrets and config live in `/data/db.sqlite3`. Authelia also writes text logs to `/data/authelia.log` (host: `storage/authelia.log`) for the fail2ban jail.

## Setup

1. Copy `.env.template` to `.env` and generate the three secrets:

   ```bash
   openssl rand -hex 32  # run once per secret (4 secrets incl. Redis)
   ```

   Create the dedicated auth network shared only by Caddy, Authelia and the user manager:

   ```bash
   docker network create homelab_auth
   ```

2. Start the stack:

   ```bash
   task up
   ```

3. Add users either from the **private-only web UI** at `https://users.lan.casalab.cloud` (PicoCSS + htmx, available only from LAN/VPN, Authelia 2FA + `admins` group) or with the helper script (generates the Argon2 hash, appends to `config/users_database.yml` and restarts Authelia):

   ```bash
   task authelia-user
   # or: ./services/authelia/add-user.sh
   ```

   To add the first admin manually, copy `config/users_database.yml.template` to `config/users_database.yml` and generate a hash with `docker run --rm --entrypoint authelia authelia/authelia:4.39.28 crypto hash generate argon2 --password '<password>'`. Both `.env` and `config/users_database.yml` are gitignored.

4. Open `https://auth.casalab.cloud`, sign in, then enroll a TOTP device under **Settings → Two-Factor Authentication** before accessing 2FA-protected sites (e.g. `caddy.casalab.cloud`).

### One-time codes

There are two different codes:

- **8-character verification code** (session elevation): Authelia asks for this before registering TOTP or changing security settings. Because no SMTP is configured, it is written to `/data/notification.txt` on the host (`services/authelia/storage/notification.txt`, readable only by root). Get the newest one yourself with:

  It is also displayed at the top of the private admin page `https://users.lan.casalab.cloud` (auto-refreshes every 15s), or from the CLI:

  ```bash
  task authelia-code
  # or: ./services/authelia/one-time-code.sh
  ```

  Codes expire after 5 minutes; if it expired, click through the verification step again to generate a fresh one.

- **6-digit TOTP code**: from your authenticator app (Aegis, Google Authenticator, Bitwarden, 1Password...). You register it once under **Settings → Two-Factor Authentication** (using the 8-character code above), then use the app's 6-digit codes for 2FA sites (`caddy.*`, `status.*`, `backup.*`, `users.lan.*`).

To receive verification codes by email instead of reading the file, configure SMTP under `notifier.smtp` in `configuration.yml`.

## User management UI (private LAN/VPN only)

`user-manager/` is a tiny Python HTTP app styled with [PicoCSS](https://picocss.com) and [htmx](https://htmx.org) (both bundled locally). It lists users and lets an admin create/delete users with Argon2id hashes matching Authelia's defaults.

- **Only** exposed at `https://users.lan.casalab.cloud` via `secure_private` + `authelia_private` — there is no public `users.casalab.cloud` site.
- Isolated on `homelab_auth` (not on `homelab_network_proxy`), and the app rejects any request whose peer IP is not Caddy's pinned `TRUSTED_PROXY` (`172.18.0.9/32`) before checking `Remote-User` and `Remote-Groups` (which Caddy also strips from client input).
- Mounts **only** `config/users_database.yml` read/write and `storage/notification.txt` read-only (shows the latest 8-character verification code at the top of the page), and writes the user file in place so Authelia's `watch: true` picks up changes in ~1s with no restart.
- Guards against deleting your own account or the last admin.

## OpenID Connect provider

Authelia acts as an OIDC 1.0 identity provider at `https://auth.casalab.cloud` (`/.well-known/openid-configuration`). Signing secrets are kept out of git:

- `config/oidc_rsa.pem` — RSA-2048 signing key, injected into `configuration.yml` via the `template` filter (`X_AUTHELIA_CONFIG_FILTERS=template`).
- `storage/oidc_hmac_secret` — token HMAC secret via `AUTHELIA_IDENTITY_PROVIDERS_OIDC_HMAC_SECRET_FILE`.
- `storage/oidc-clients.txt` — plaintext `client_secret` values to paste into each app (gitignored, included in `task backup`). Only PBKDF2 hashes live in `configuration.yml`.

Registered clients (`beszel` and `memos` require `two_factor`; `jellyfin` stays `one_factor` for TV/native app compatibility):

| Client | App URL | Redirect URI |
|---|---|---|
| `beszel` | `https://monitoring.casalab.cloud` | `/api/oauth2-redirect` and `/` (used with `OAUTH_DISABLE_POPUP=true`) |
| `memos` | `https://notes.casalab.cloud` | `/auth/callback` |
| `jellyfin` | `https://player.casalab.cloud` | `/sso/OID/redirect/authelia` (also `/sso/OID/r/authelia` and `media-station.*` variants) |

## Adding a service

Add the Caddy labels to that service's `docker-compose.yml` and recreate it:

```yaml
    labels:
      caddy: myservice.{$$DOMAIN}
      caddy.import_0: secure
      caddy.import_1: authelia
      caddy.reverse_proxy: "{{upstreams 8080}}"
      caddy_1: myservice.lan.{$$DOMAIN}
      caddy_1.import_0: secure_private
      caddy_1.import_1: authelia_private
      caddy_1.reverse_proxy: "{{upstreams 8080}}"
```

`authelia_private` restricts forward-auth to LAN/VPN IPs so `secure_private`'s `403` allowlist still applies to external requests. Add explicit domain rules to `config/configuration.yml` if the new service needs `two_factor` or `bypass`.

## Environment

| Variable | Description |
|---|---|
| `SERVICE_HOSTNAME` | Container hostname (`authelia`) |
| `SERVICE_NAME` | Container name (`admin_authelia`) |
| `SERVICE_ROOT` | Absolute path to this service folder |
| `HOMELAB_NETWORK` | External proxy network (`homelab_network_proxy`) |
| `REDIS_HOSTNAME` | Redis hostname (`authelia_redis`, matches `session.redis.host`) |
| `REDIS_NAME` | Redis container name (`admin_authelia_redis`) |
| `CADDY_PROXY_IP` | Pinned Caddy IP on `homelab_network_proxy` (`172.18.0.9`), used for `user-manager`'s `TRUSTED_PROXY` |
| `AUTHELIA_SESSION_SECRET` | Session cookie encryption key |
| `AUTHELIA_STORAGE_ENCRYPTION_KEY` | Encrypts SQLite storage |
| `AUTHELIA_IDENTITY_VALIDATION_RESET_PASSWORD_JWT_SECRET` | Signs identity validation / reset-password tokens |
| `AUTHELIA_SESSION_REDIS_PASSWORD` | Redis `--requirepass` password, also read by Authelia |
| `AUTHELIA_IDENTITY_PROVIDERS_OIDC_HMAC_SECRET_FILE` | Path to OIDC token HMAC secret (`/data/oidc_hmac_secret`) |
| `X_AUTHELIA_CONFIG_FILTERS` | `template`, enables `{{ secret ... }}` for the OIDC RSA key |

Authelia automatically reads those `AUTHELIA_*` variables from `env_file`; they must not be added to `configuration.yml`.

## Access

- Portal: `https://auth.casalab.cloud` (public) or `https://auth.lan.casalab.cloud` (LAN/VPN only)
- User management: `https://users.lan.casalab.cloud` (LAN/VPN only, admins + 2FA)

## Volumes

| Mount | Purpose |
|---|---|
| `${SERVICE_ROOT}/config:/config:ro` | `configuration.yml`, `oidc_rsa.pem`, `users_database.yml` |
| `${SERVICE_ROOT}/config/users_database.yml:/config/users_database.yml` | Same file, rw for `user-manager` only |
| `${SERVICE_ROOT}/storage:/data` | SQLite database, `authelia.log` (fail2ban), notification log, OIDC HMAC secret and client secrets |

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service (recreate to apply config/label changes)
task update
```

`task backup` includes `config/`, `storage/` and `.env`, so user accounts, TOTP registrations and secrets are preserved together.
