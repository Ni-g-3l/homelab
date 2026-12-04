# 🏠 Homelab - LazyBackup

Self-hosted **From → To** backup panel: files, Docker volumes, databases and Git repos from any server to a local disk, SSH host, S3 bucket or a friend's machine. Shows last/next run, flags overdue jobs and sends failure alerts.

Upstream: [lazy.zic.ar](https://lazy.zic.ar/) · [GitHub](https://github.com/Ceneka/lazybackup) · base image `ghcr.io/ceneka/lazybackup:latest`

`Dockerfile` adds the Docker CLI to the official image; it is built locally as `lazybackup-local:latest`. The official image does not include a CLI, so mounting the socket alone is not enough for local volume backups.

## Configuration

### Environment variables

| Variable | Description |
|---|---|
| `SERVICE_HOSTNAME` | Container hostname / NPM upstream host (`lazybackup`) |
| `SERVICE_NAME` | Container name (`admin_lazybackup`) |
| `DOMAIN` | Homelab domain used for the public URL |
| `SSH_KEYS_PATH` | Directory of SSH private keys the app may use, mounted read-only at `/root/.ssh` |
| `NFS_ADDRESS` | NAS IP (`192.168.1.16`) |
| `NFS_VOLUME_PATH` | NFS share used for backups (`/volume1/backups`) |
| `AUTH_TRUST_PROXY` | Trust NPM's `X-Forwarded-*` headers (WebAuthn / login backoff) |
| `AUTH_PUBLIC_URL` | Public origin for passkeys and CSRF (`https://backup.casalab.cloud`) |
| `AUTH_COOKIE_SECURE` | Secure session cookie; unset if you ever use plain HTTP |

Container-only settings in `docker-compose.yml`: `HOSTNAME=0.0.0.0` (the app binds to `process.env.HOSTNAME`), `DATABASE_URL=file:/app/data/data.db`, `BACKUP_STORAGE_PATH=/backups`. HSTS is left to NPM.

### Volumes

| Mount | Purpose |
|---|---|
| `${SERVICE_ROOT}/storage/data:/app/data` | SQLite database, SSH `known_hosts`, app state |
| `${NFS_ADDRESS}:${NFS_VOLUME_PATH}:/backups` (also `/app/backups`) | Backup payloads on the NAS |
| `${SSH_KEYS_PATH}:/root/.ssh:ro` | Dedicated key directory - do **not** point this at all of `~/.ssh` |
| `/var/run/docker.sock:/var/run/docker.sock` | Host Docker daemon, needed to list and pack local Docker volumes / `docker exec` DB dumps |

The "Homelab" backup job rsyncs `/home/homelab` as `nig3l` (uid 1000), so
`storage/data/` must be readable by that uid. The container writes its database
and `ssh_known_hosts` as root with mode `0600`; keep both files owned by
`1000:1000` (they remain writable by the root-run container).

### Prerequisite

`/volume1/backups` must be created on the NAS **and exported to this host** before starting the stack (as of writing, the NAS only exports `/volume1/media`). Verify with:

```bash
showmount -e 192.168.1.16
```

See also the general [storage docs](../../hardware/storage.md). The same NFS volume is mounted at both `/backups` and `/app/backups` because older docs/examples use either path.

## Access

Port 3000 is intentionally **not published**. Create a proxy host in Nginx Proxy Manager:

- Domain: `backup.casalab.cloud`
- Scheme: `http`, Forward Host: `lazybackup`, Forward Port: `3000`
- SSL: request a certificate and force HTTPS (the app's HTTPS env settings assume this)

On the first visit, **set an app password** (Settings → General) - a fresh instance is otherwise open to anyone who can reach the address. Then add servers/S3 profiles under Connections and create backups with **From → To**, validate them, and set a cron schedule. Set the app timezone in Settings → General so schedules fire when expected.

Optional: use Settings → Encrypt to create an age key and export it (store a copy outside this host). Failure webhooks and success pings are also configured in Settings → General.

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service (pull + recreate)
task update
```

`task backup` includes `storage/data` and `.env`, but **not** `ssh/` (private keys should be exported separately from Settings).

`task update` rebuilds the custom image on `up` (`docker compose pull` skips it via `pull_policy: build`). To pick up a new base image, run `docker compose build --pull && docker compose up -d`.

### ⚠️ Docker socket access

Mounting `/var/run/docker.sock` gives this container **root-equivalent control of the host Docker daemon** (it can start privileged containers and access host files through mounts). Keep the app password enabled, do not expose it to untrusted users, and remove the socket mount if you only back up via SSH/S3/Bro. Local volume packing also needs the host to be able to run the temporary `alpine` helper image.
