# 🏠 Homelab - Fusion

Clean, distraction-free RSS reader ([0x2E/fusion](https://github.com/0x2E/fusion)).

## Authentication (Authelia OIDC)

Fusion uses single sign-on via Authelia OIDC; the local `PASSWORD` was removed. OIDC is enabled with `FUSION_OIDC_ISSUER`, `FUSION_OIDC_CLIENT_ID`, `FUSION_OIDC_CLIENT_SECRET` and `FUSION_OIDC_ALLOWED_USER` (Authelia's `sub` UUID `27c2aaaa-c268-4f68-bb20-95ff4bb5d78a` for `nig3l`), with `require_pkce: true` (S256) on the Authelia `fusion` client. Fusion checks `email` first and falls back to `sub`; Authelia's ID token has no `email` claim here, so the `sub` UUID is used.

Fusion derives its callback from the request host (`https://<host>/api/oidc/callback`), so the single Authelia client covers both `rss.{$DOMAIN}` / `rss.lan.{$DOMAIN}` and `reader.{$DOMAIN}` / `reader.lan.{$DOMAIN}`, all listed in `redirect_uris` in `services/authelia/config/configuration.yml`.

> **Third-party RSS clients:** Fever and Google Reader APIs require a password and are disabled in OIDC-only mode (`Fever API is disabled because no password is set`). To use Reeder/NetNewsWire/etc., set `FUSION_PASSWORD` again alongside the OIDC variables (password + OIDC can coexist).

## Configuration

### Environment variables

| Variable | Description |
|---|---|
| `SERVICE_HOSTNAME` | Container hostname |
| `SERVICE_NAME` | Container name |
| `DOMAIN` | Homelab domain used in OIDC issuer/labels |
| `FUSION_OIDC_ISSUER` | Authelia issuer URL (`https://auth.casalab.cloud`) |
| `FUSION_OIDC_CLIENT_ID` | OIDC client ID (`fusion`) |
| `FUSION_OIDC_CLIENT_SECRET` | OIDC client secret (secret, `.env` only) |
| `FUSION_OIDC_ALLOWED_USER` | Only this email/subject may log in |
| `FUSION_TRUSTED_PROXIES` | Caddy's proxy IP for login rate limiting / client IP |

### Volumes

- `./storage/data:/data` - SQLite database (`fusion.db`)

## Caddy labels

`rss.{$$DOMAIN}`, `reader.{$$DOMAIN}` (public) and `rss.lan.{$$DOMAIN}`, `reader.lan.{$$DOMAIN}` (private) all proxy to `{{upstreams 8080}}` with `secure`/`secure_private` + `authelia`/`authelia_private` and strip the Authelia session cookie from upstream requests.

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service
task update
```
