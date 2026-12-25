![HEADER](./.media/header.jpg)

# Selfhosted Homelab

This repository contains all information and config files about my selfhosted homelab.

## Architecture

```
                        ┌──────────────┐
                        │   Internet    │
                        └──────┬───────┘
                               │
                        ┌──────┴───────┐
                        ▼              ▼
                    ┌────────┐  ┌──────────┐
                    │ Caddy  │  │  OpenVPN  │
                    │ 80/443 │  │ 1194/udp  │
                    └───┬────┘  └──────────┘
                        │
              ┌─────────┼─────────┬─────────┐
              │         │         │         │
              ▼         ▼         ▼         ▼
          ┌──────┐ ┌────────┐ ┌──────┐ ┌────────┐
          │Jelly │ │Heimdall│ │Fusion│ │JDownld │
          │ fin  │ │        │ │      │ │ loader │
          └──┬───┘ └────────┘ └──────┘ └───┬────┘
             │                              │
             └──────────────┬───────────────┘
                            ▼
                       ┌────────┐
                       │  NAS   │
                       │ (NFS)  │
                       └────────┘

    Infrastructure (connects to all services above):
    ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
    │   Watchtower    │  │     Beszel      │  │  Uptime Kuma    │
    │  auto-updater   │  │    monitoring   │  │ uptime + alerts │
    └─────────────────┘  └─────────────────┘  └─────────────────┘
    ┌─────────────────┐          ┌─────────────────┐
    │   LazyBackup    │─── NFS ─►│   NAS backups   │
    │     backups     │          │  /volume1/...   │
    └─────────────────┘          └─────────────────┘

    Auth: Caddy forward_auth -> Authelia (+ Redis) enforces 1FA/2FA per domain.
```

## Quick Start

```bash
# One-liner install (curl | bash)
curl -fsSL https://raw.githubusercontent.com/Ni-g-3l/homelab/main/scripts/bootstrap.sh | bash -s all

# Or clone and run manually
git clone https://github.com/Ni-g-3l/homelab.git
cd homelab
task install
```

## Setup Summary

* [Operating System](./hardware/os.md)
* [Security](./hardware/security.md)
* [Storage](./hardware/storage.md)
* [Docker & Networks](./software/docker.md)

## Available Services

* Reverse Proxy: [Caddy](./services/caddy/README.md) - Label-driven HTTPS proxy with public/private domains
* Authentication: [Authelia](./services/authelia/README.md) - SSO / 2FA forward-auth for protected sites
* Monitoring:
    * [Beszel](./services/beszel/README.md) - Server/host monitoring
    * [Uptime Kuma](./services/uptimekuma/README.md) - Service uptime monitoring with Discord alerts
* Backup: [LazyBackup](./services/lazybackup/README.md) - Scheduled backups to SSH, S3 or NAS storage
* VPN: [OpenVPN](./services/openvpn/README.md)
* Dashboard: [Heimdall](./services/heimdall/README.md)
* Notes: [Memos](./services/memos/README.md) - Note-taking service
* Media:
    * [Jellyfin](./services/jellyfin/README.md) - Media server
    * [JDownloader](./services/jdownloader/README.md) - Download manager
    * [Fusion](./services/fusion/README.md) - RSS reader
* Automation:
    * [Watchtower](./services/watchtower/README.md) - Auto-updater
    * [Home Assistant](./services/homeassistant/README.md) - Home automation platform

## How to ?

### Deploy new service

```bash
task new
```

This command will launch a [Copier](https://copier.readthedocs.io/en/latest/) template and deploy a new service folder inside `services/`.

### Manage Service

Each service deployed with the service template comes with a set of commands to handle the service through Docker Compose.

```bash
# Start container
task up

# Stop container
task down

# Update container
task update
```

### Backup

Back up all service configs and data:

```bash
task backup
```

### Update All Services

Update all Docker services at once:

```bash
task update-all
```

### Server Setup

Provision a new server or rerun specific setup steps:

```bash
# Interactive menu
./scripts/bootstrap.sh

# Or via task
task setup -- docker
```
