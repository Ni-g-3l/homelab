# 🏠 Homelab - Home Assistant

Open-source home automation platform running as [Home Assistant Container](https://www.home-assistant.io/installation/linux#install-home-assistant-container) (`ghcr.io/home-assistant/home-assistant:stable`).

This installation type does **not** include the Supervisor or apps. Add-ons must be replaced by standalone containers (many of which already exist in this homelab).

## Configuration

### Environment variables

| Variable | Description |
|---|---|
| `SERVICE_HOSTNAME` | Container hostname / Caddy upstream host |
| `SERVICE_NAME` | Container name (`automation_homeassistant`) |
| `SERVICE_ROOT` | Absolute path to this service folder |
| `SERVICE_NETWORK` | Internal per-service Docker network |
| `HOMELAB_NETWORK` | External proxy network (`homelab_network_proxy`) |
| `DOMAIN` | Homelab domain used for the public URL (`casalab.cloud`) |

`TZ` is set to `Europe/Paris` in `docker-compose.yml`; change it there if needed.

### Volumes

| Mount | Purpose |
|---|---|
| `${SERVICE_ROOT}/config:/config` | Home Assistant configuration, `.storage`, automations and the SQLite database |
| `/etc/localtime:/etc/localtime:ro` | Host timezone inside the container |
| `${SERVICE_ROOT}/storage/matter-server:/data` | Matter fabric data (owned by uid 1000) |

### Networking / Access

`network_mode: host` is used (as recommended upstream) so mDNS/SSDP discovery, Bluetooth and IPv6/Thread work. Port 8123 is bound on the host and reached through Caddy's static site blocks in `services/caddy/Caddyfile`:

- Public: `home.casalab.cloud`, `ha.casalab.cloud`, `homeassistant.casalab.cloud`
- Private: `home.lan.casalab.cloud`, `ha.lan.casalab.cloud`, `homeassistant.lan.casalab.cloud`
- Upstream: `192.168.1.18:8123` (HA cannot join `homelab_network_proxy` because of host networking)
- Caddy's `reverse_proxy` forwards WebSockets automatically (needed for `/api/websocket`)

Do not open 8123 in the firewall: access should go through Caddy only.

> **HA 2026.12+:** HTTP settings are stored in `config/.storage/http` (`data.stable`), not `configuration.yaml` — YAML is ignored once `yaml_migration_done: true`. This instance has `use_x_forwarded_for: true` and `trusted_proxies: ["172.18.0.0/16", "172.22.0.0/16"]` (the Docker networks Caddy uses when forwarding to the host IP). Without that, HA rejects Caddy's forwarded requests with **400 Bad Request**. These settings can also be changed in Settings → System → Network.

Finish the onboarding on first visit (user, password, location). Enable two-factor authentication before exposing the instance publicly.

### Thread / Aqara M100

The M100's USB port is **power only** — it has no serial data device and `devices:` passthrough is not needed. It joins the LAN over 2.4 GHz Wi-Fi and already contains a Thread border router, so HA itself does not need to become one (the OpenThread add-on is unavailable in Container anyway).

1. Add the M100 in the Aqara Home app on 2.4 GHz Wi-Fi and update its firmware.
2. In HA, add the **Thread** integration. With host networking it discovers the M100 via mDNS. Sync the Thread credentials with the HA Companion app under **Settings → Connectivity → Thread** and make that network preferred.
3. Add Matter-over-Thread devices from the Companion app (requires the Matter Server below).
4. To bring the M100's Zigbee devices into HA, generate the "Third-Party Matter Ecosystems" pairing code in Aqara Home and add it as a Matter bridge device.

### Matter Server

The same `docker-compose.yml` also runs `matter-server` from `ghcr.io/matter-js/matterjs-server:stable` (the maintained successor to the archived `python-matter-server`). It uses host networking for IPv6/mDNS and listens only on `127.0.0.1:5580`, so only Home Assistant on this host can reach its WebSocket API. The web dashboard is at `http://127.0.0.1:5580/` on the host; fabric data lives in `storage/matter-server/` and is picked up by `task backup`.

In HA, go to **Settings → Devices & services → Add integration → Matter**, deselect the option that installs the Matter Server app (add-ons don't exist in Container), then provide this URL when prompted:

```
ws://127.0.0.1:5580/ws
```

Home Assistant does not officially support Matter on Container installs — the official Matter Server app only exists on HA OS — but this container setup works. See the upstream [Matter](https://www.home-assistant.io/integrations/matter/) and [Matter.js Server](https://github.com/matter-js/matterjs-server) docs for details.

### Optional hardware and settings

- Serial/Zigbee dongles: uncomment the `devices:` entry (add `privileged: true` only if your integration needs it); make sure the host user can read `/dev/ttyUSB*`.
- Bluetooth: uncomment the `/run/dbus:/run/dbus:ro` mount.
- `stop_grace_period: 60s` gives Home Assistant time to close its SQLite database cleanly on `task down`/`task update` (see upstream docs).

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service
task update
```

`task update` recreates the container, which also applies changes to `stop_grace_period` and `devices`.

`task backup` includes `config/` and `.env`. Stop the service before restoring a backup so the database is not copied while in use.

The container runs as `1000:1000` (`user:` in `docker-compose.yml`), so files HA writes are owned by the host user and rsync/LazyBackup can read them. This is not an officially supported HA Container configuration — if an integration needs root privileges (USB dongles, some hardware access), remove `user:` and re-own the config manually after those changes:

```bash
docker exec -u root automation_homeassistant chown -R 1000:1000 /config
```
