# 🏠 Homelab - Caddy

Label-driven reverse proxy replacing Nginx Proxy Manager, plus a Layer 4 SSH gateway. Custom image built from [`Dockerfile`](./Dockerfile) (Caddy 2.11.7 + [caddy-docker-proxy](https://github.com/lucaslorentz/caddy-docker-proxy) v2.13.1 + [caddy-l4](https://github.com/mholt/caddy-l4) v0.1.3), which watches Docker events and generates/reloads the Caddyfile with zero downtime.

## How it works

- `Caddyfile` (mounted read-only at `/etc/caddy/Caddyfile`, loaded via `CADDY_DOCKER_CADDYFILE_PATH`) holds global options, reusable snippets (`secure`, `secure_private`, `authelia`, `authelia_private`, `dashboard`), the static Home Assistant sites, and the read-only config dashboard.
- Every other service declares its sites with Docker labels in its own `docker-compose.yml`.
- `CADDY_INGRESS_NETWORKS=homelab_network_proxy` tells the plugin which network to use for `{{upstreams <port>}}`.
- Caddy is pinned to `172.18.0.9` on `homelab_network_proxy` (`CADDY_PROXY_IP`), so Navidrome's `ND_EXTAUTH_TRUSTEDSOURCES` and Authelia's `user-manager` peer-IP check remain valid across recreates.
- `homelab_auth` is a dedicated external Docker network shared only with Caddy, Authelia and the Authelia user manager: `docker network create homelab_auth`.
- Caddy is the edge proxy: no `trusted_proxies` is configured, so client-supplied `X-Forwarded-*` headers are ignored and replaced by Caddy.
- Ports 22/80/443 are published; no web admin port (81) is exposed.
- **SSH gateway:** `layer4` in `Caddyfile` listens on TCP `:22`, checks the `@ssh ssh` matcher (closing non-SSH connections), and proxies to `host.docker.internal:8651` — the host's `sshd` configured with `Port 8651` (see [security docs](../../hardware/security.md)). Port 8651 is not exposed externally; optionally allow it from LAN/VPN as a break-glass path. `extra_hosts: host.docker.internal:host-gateway` resolves the host from inside the container.

### Label template

The base domain is defined **once** in `services/caddy/.env` (`DOMAIN=casalab.cloud`). Service compose files never spell out the full domain: they use `{$$DOMAIN}`, which Compose renders as `{$DOMAIN}` and Caddy expands from its own environment when loading the generated Caddyfile.

```yaml
    labels:
      caddy: notes.{$$DOMAIN}
      caddy.import_0: secure
      caddy.import_1: authelia
      caddy.reverse_proxy: "{{upstreams 5230}}"
      caddy_1: notes.lan.{$$DOMAIN}
      caddy_1.import_0: secure_private
      caddy_1.import_1: authelia_private
      caddy_1.reverse_proxy: "{{upstreams 5230}}"
```

Use `caddy.import_0`, `caddy.import_1`, ... whenever a site needs more than one snippet. On private (`*.lan.`) sites, import `authelia_private` instead of `authelia` so the LAN/VPN allowlist is checked before forward-auth. Omit the Authelia import on services that expose non-browser clients (e.g. Jellyfin, JDownloader) or on the Authelia portal itself.

For Authelia-protected sites, also add `caddy.reverse_proxy.header_up: 'Cookie "authelia_session=[^;]+" "authelia_session=_"'` (and `caddy_1.reverse_proxy.header_up`, etc.) so upstream apps never receive the `.casalab.cloud` SSO session cookie.

For the apex domain, quote the label so YAML doesn't treat `{...}` as a flow mapping: `caddy: "{$$DOMAIN}"`. In `Caddyfile` itself (not a Compose file), use `{$DOMAIN}` directly.

`caddy` creates a public site block; `caddy_1`, `caddy_2`, ... create additional isolated site blocks on the same container (needed for multiple domains/upstreams). The generated config is saved at `/config/caddy/Caddyfile.autosave` and can be inspected with:

```bash
docker exec admin_caddy cat /config/caddy/Caddyfile.autosave
```

## Public and private addresses

| Scope | Domain | TLS | DNS |
|-------|--------|-----|-----|
| Public | `*.casalab.cloud` | Let's Encrypt (automatic, auto-renewing) | Public DNS → server's public IP |
| Private | `*.lan.casalab.cloud` | `tls internal` (Caddy local CA) | Split DNS on LAN / OpenVPN → `192.168.1.18` only |

The `secure` snippet sets HSTS (`max-age=31536000; includeSubDomains`, deliberately without `preload`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, a restrictive `Content-Security-Policy` (`frame-ancestors 'none'; base-uri 'none'`), `Permissions-Policy`, `Referrer-Policy`, and removes the `Server` header. `secure_private` adds `tls internal`, stricter referrer policy **and a `remote_ip` allowlist** limited to the real LAN/VPN ranges (`192.168.1.0/24`, `192.168.254.0/24`, `192.168.255.0/24`, `127.0.0.1/32`) — Docker bridge ranges are intentionally excluded so containers cannot bypass the "private" boundary. Docker's inbound DNAT preserves real client IPs, so these rules match your actual LAN/VPN addresses.

To trust the internal CA on a client, export `/data/caddy/pki/authorities/local/root.crt` from the container and install it in that client's trust store (or use `caddy trust` on the host).

## Authentication (Authelia)

The `authelia` / `authelia_private` snippets forward requests to `authelia:9091/api/authz/forward-auth` and copy `Remote-User`, `Remote-Groups`, `Remote-Email` and `Remote-Name` to the upstream. Authelia's [configuration](../../services/authelia/config/configuration.yml) decides the required factor by domain:

- **2FA by default** (`default_policy: two_factor`): all sites behind forward-auth except the explicit low-risk 1FA exceptions below
- **1FA** (password) exceptions: `casalab.cloud` (Heimdall), `music.*` (Navidrome), `rss.*`, `reader.*` (Fusion)
- **Bypass**: `auth.casalab.cloud` / `auth.lan.casalab.cloud` (the login portal itself)

Both `authelia` and `authelia_private` explicitly strip client-supplied `Remote-*` headers before forward-auth (defense-in-depth on top of Caddy's patched `copy_headers`).

Unauthenticated requests are redirected to `https://auth.{$DOMAIN}`. Both snippets strip `Authorization` from the `forward_auth` subrequest (`header_up -Authorization`) because PocketBase/Beszel sends a raw `Authorization: <token>` header without a `Bearer` scheme, which Authelia rejects; the header is still passed untouched to the upstream app. The current rollout covers Heimdall, Memos, Fusion, Beszel, Navidrome, Uptime Kuma, LazyBackup and the Caddy dashboard; the Authelia portal, Home Assistant and JDownloader are intentionally excluded.

## Certificates

The 20 existing Let's Encrypt certificates were imported into Caddy's ACME storage at `/data/caddy/certificates/acme-v02.api.letsencrypt.org-directory/<domain>/` (`.crt`, `.key`, `.json`) so Caddy serves the **same certificates** immediately and renews them via its own ACME account (`CADDY_EMAIL=admin@casalab.cloud`).

To import another certificate later, place `fullchain.pem` as `<domain>.crt`, `privkey.pem` as `<domain>.key`, and `{"sans":["<domain>"],"issuer_data":null}` as `<domain>.json` in that directory and recreate the container.

## Read-only configuration dashboard

Two names serve the same read-only dashboard built with [PicoCSS](https://picocss.com) and [htmx](https://htmx.org), both bundled locally in `dashboard/` (no CDN needed):

- `https://caddy.{$DOMAIN}` — public Let's Encrypt certificate (no custom CA needed for phones on Wi-Fi), but **also restricted to the LAN/VPN `remote_ip` allowlist** plus Authelia 2FA, so the full Caddy config is never exposed to the Internet.
- `https://caddy.lan.{$DOMAIN}` — private name with `tls internal` and the LAN/VPN `remote_ip` allowlist.

htmx drives `GET /config/` on load, on *Refresh* click, and every 30s; the page renders sites (public/private), upstreams, security badges, and TLS automation policies, with a search/filter bar and expandable route JSON.

Both names are protected by Authelia 2FA, restricted to LAN/VPN IPs, and only `GET`/`HEAD` on `/config*` is proxied — all other methods get `405`. The `authelia_session` cookie is redacted before proxying to the admin API. Caddy's admin API itself remains bound to `127.0.0.1:2019` inside the container and is never published.

## Environment variables

| Variable | Description |
|---|---|
| `SERVICE_HOSTNAME` | Container hostname (`caddy`) |
| `SERVICE_NAME` | Container name (`admin_caddy`) |
| `SERVICE_ROOT` | Absolute path to this service folder |
| `HOMELAB_NETWORK` | External proxy network (`homelab_network_proxy`) |
| `DOMAIN` | Homelab domain (`casalab.cloud`) |
| `CADDY_EMAIL` | ACME account email (`admin@casalab.cloud`) |
| `CADDY_PROXY_IP` | Static IP on `homelab_network_proxy` (`172.18.0.9`) |

`$` in `.env` values must be doubled (`$$`) because Compose interpolates `env_file` values.

## Volumes

| Mount | Purpose |
|---|---|
| `/var/run/docker.sock:/var/run/docker.sock:ro` | Read-only Docker access for label discovery |
| `${SERVICE_ROOT}/storage/data:/data` | ACME account, certificates, internal CA, `instance.uuid` |
| `${SERVICE_ROOT}/storage/config:/config` | `Caddyfile.autosave`, generated config |
| `${SERVICE_ROOT}/Caddyfile:/etc/caddy/Caddyfile:ro` | Base Caddyfile |
| `${SERVICE_ROOT}/dashboard:/config/dashboard:ro` | Read-only dashboard HTML |

## Access

- Public: `https://<name>.casalab.cloud` (e.g. `status.casalab.cloud`)
- Private: `https://<name>.lan.casalab.cloud` (e.g. `status.lan.casalab.cloud`)
- Dashboard: `https://caddy.casalab.cloud` (LE cert, LAN/VPN only + Authelia 2FA) or `https://caddy.lan.casalab.cloud` (internal CA, LAN/VPN only + Authelia 2FA)

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service (recreate to apply label/Caddyfile changes)
task update
```

`task backup` includes `storage/data` and `.env`, preserving certificates and the ACME account. After adding labels to another service, recreate that container (`task up` in its folder) — Caddy picks up the change automatically.

## Security notes

- Sharing `/var/run/docker.sock` (even read-only) gives significant visibility into the host Docker daemon; keep Caddy behind authentication and do not expose management endpoints publicly.
- UFW still allows only 80/443 for web traffic; fail2ban protects both SSH and Authelia failed logins (see [security docs](../../hardware/security.md)).
- Home Assistant uses `network_mode: host`, so its sites are static in `Caddyfile` pointing at `192.168.1.18:8123` (Caddy automatically forwards WebSockets).
