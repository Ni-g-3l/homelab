# 🏠 Homelab - Uptime Kuma

Self-hosted uptime monitoring with HTTP(s), TCP port, ping, Docker container, DNS and push monitors, status pages and notifications. Base image: `louislam/uptime-kuma:2` (recommended v2 tag per the upstream [Docker Tags](https://github.com/louislam/uptime-kuma/wiki/Docker-Tags) wiki).

## Configuration

### Environment variables

| Variable | Description |
|---|---|
| `SERVICE_HOSTNAME` | Container hostname / Caddy upstream (`uptimekuma`) |
| `SERVICE_NAME` | Container name (`admin_uptimekuma`) |
| `SERVICE_ROOT` | Absolute path to this service folder |
| `SERVICE_NETWORK` | Internal per-service Docker network |
| `HOMELAB_NETWORK` | External proxy network (`homelab_network_proxy`) |
| `DOMAIN` | Homelab domain used for the public URL (`casalab.cloud`) |
| `DISCORD_WEBHOOK_URL` | Discord webhook URL for alert notifications (secret, `.env` only) |

`TZ` (`Europe/Paris`) and `UPTIME_KUMA_DB_TYPE` (`sqlite`) are set in `docker-compose.yml`; the latter skips v2's interactive database setup screen on a fresh install.

The container runs as root (image default) so it can access `/var/run/docker.sock`. Database files are readable by the host user for `task backup`.

### Volumes

| Mount | Purpose |
|---|---|
| `${SERVICE_ROOT}/storage/data:/app/data` | Uptime Kuma SQLite database (`kuma.db`), `db-config.json`, JWT secret, uploads and screenshots |
| `/var/run/docker.sock:/var/run/docker.sock` | Host Docker daemon, required for Docker container monitoring |

### Networking / Access

Port 3001 is intentionally **not published**. Caddy proxies `status.casalab.cloud`
(public) and `status.lan.casalab.cloud` (private) to `{{upstreams 3001}}` via
labels in `docker-compose.yml` (see [Caddy docs](../caddy/README.md)).

Finish the initial admin account onboarding on the first visit. Access is gated by Caddy + Authelia (`status.casalab.cloud` / `status.lan.casalab.cloud`), and Uptime Kuma's built-in auth is disabled (`setting.disableAuth = 1` in `kuma.db`) so Authelia is the only login prompt. Because port 3001 is not published, only containers on `homelab_network_proxy` can bypass the proxy — keep that network trusted.

## Docker container monitoring

Following the upstream [How to Monitor Docker Containers](https://github.com/louislam/uptime-kuma/wiki/How-to-Monitor-Docker-Containers) guide (Method 1), the host's `/var/run/docker.sock` is shared with the container. In Uptime Kuma:

1. Go to **Settings → Docker Hosts → Add Docker Host**:
   - Name: `Local Docker` (or similar)
   - Connection Type: `socket`
   - Docker Daemon: `/var/run/docker.sock`
   - Click **Test**, then **Save**.
2. Add a monitor per container: **Add New Monitor → Monitor Type: Docker Container**:
   - Docker Host: `Local Docker`
   - Docker Container: the container name (e.g. `admin_caddy`, `mediacenter_jellyfin`)
   - Check Interval: `60` seconds (or your preference)
   - Notifications: select the Discord notification below
3. Repeat for every container you want alerts on (the homelab containers are pre-configured in this instance — see below).

A container is **UP** when running (and healthy, if it defines a healthcheck), **DOWN** when stopped/exited/restarting.

> ⚠️ **Security:** Sharing the Docker socket gives Uptime Kuma full control over the host Docker daemon. Do not expose this instance directly to the Internet without additional protection; access it through Caddy and enable authentication/2FA.

## Discord integration

`DISCORD_WEBHOOK_URL` in `.env` holds a dedicated Discord webhook URL (Discord channel → *Edit Channel* → *Integrations* → *Webhooks* → *New Webhook*). To rotate it, create a new webhook, update `.env`, and change the webhook URL in **Settings → Notifications → Discord**.

This instance is pre-configured with a default **Discord** notification (display name `Uptime Kuma`) attached to all container monitors, so Up/Down alerts are posted as Discord embeds with service name, container, time and status/error. After onboarding, verify it under **Settings → Notifications** with **Test**, and keep **Default** enabled so any new monitor inherits it automatically.

## Pre-configured monitors & auto-sync

`storage/data/kuma.db` in this homelab is initialized with:

- The `Discord` default notification (webhook from `.env`)
- The `Local Docker` Docker host (`/var/run/docker.sock`)
- One Docker Container monitor per homelab container, each linked to the Discord notification, with a 60-second check interval

A host cron job (`*/5 * * * *`) runs `sync-monitors.sh`, which compares `docker ps` with Uptime Kuma's Docker monitors and automatically creates a monitor (with the Discord notification attached) for every new container. No manual UI work is needed when deploying a new service; within 5 minutes it is monitored.

- `sync-monitors.js` runs via `louislam/uptime-kuma:2` (using its bundled Node modules), shares `admin_uptimekuma`'s network namespace and mounts `/var/run/docker.sock` and `storage/data` read-only.
- It authenticates through Uptime Kuma's `loginByToken` Socket.IO event with a JWT signed using `jwtSecret` from `kuma.db` — no admin password is stored in plain text.
- The temporary sync container excludes itself from discovery.
- Stale monitors for removed containers are **not** deleted by default; run `SYNC_REMOVE_STALE=true ./sync-monitors.sh` to remove monitors whose name matches a container that no longer exists, or add `SYNC_REMOVE_STALE=true` to the cron entry.
- Logs: `storage/sync.log`.
- To install the cron job on a fresh host:

```bash
(crontab -l 2>/dev/null; echo '*/5 * * * * /home/homelab/services/uptimekuma/sync-monitors.sh >> /home/homelab/services/uptimekuma/storage/sync.log 2>&1') | crontab -
```

Monitors reflect the actual container state: stopped or restarting containers (e.g. `admin_openvpn`, `mediacenter_jellyfin`) trigger DOWN alerts until they are running again.

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service
task update
```

`task backup` includes `storage/data` and `.env`, so the database (notification + monitors) and webhook secret are preserved.

## Logs

```bash
docker compose logs -f
```
