# Storage

## NFS Mount

NFS allows sharing directories across the network.

### Prerequisites

```bash
sudo apt install nfs-common
```

### Configuration

Shares are mounted on the **host** via `/etc/fstab` with `x-systemd.automount` so
boot does not block on the NAS and mounts are retried on first access:

```
192.168.1.16:/volume1/media      /mnt/nas/media    nfs rsize=8192,wsize=8192,timeo=14,intr,_netdev,x-systemd.automount,x-systemd.device-timeout=30 0 0
192.168.1.17:/volume1/archive    /mnt/nas/archive  nfs rsize=8192,wsize=8192,timeo=14,intr,_netdev,rw,x-systemd.automount,x-systemd.device-timeout=30 0 0
```

| Option | Description |
|--------|-------------|
| `rsize/wsize` | Read/write buffer size |
| `timeo` | Timeout in deciseconds |
| `intr` | Allow interrupts on failed requests |
| `_netdev` | Wait for network before mounting |
| `x-systemd.automount` | Mount lazily on first access instead of blocking boot |
| `x-systemd.device-timeout=30` | Fail the device wait after 30s rather than hanging boot |

### Apply Changes

```bash
sudo systemctl daemon-reload
sudo systemctl start mnt-nas-media.automount mnt-nas-archive.automount
```

These `.automount` units are generated from `/etc/fstab` — do not `systemctl enable` them.

### Verify Mount

```bash
mount | grep /mnt/nas
df -h | grep nfs
ls /mnt/nas/media /mnt/nas/archive/homelab
```

### Docker containers

Compose keeps the named Docker volumes (`navidrome-media`, `jellyfin-media`,
`jdownloader-output`, `lazybackup-backups`), but backs them with a bind to the
host automount instead of `driver_opts: type: nfs`:

```yaml
volumes:
  navidrome-media:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /mnt/nas/media
```

This is deliberate: with `type: nfs`, Docker's local volume driver calls
`mount -t nfs` itself at container start (bypassing `/etc/fstab`), and
`restart: unless-stopped` only restarts containers after a process exit — **not**
when Docker fails to mount an NFS volume at daemon start (which happened during
network/NAS outages). With the host automount, the mount point always exists, so
Docker can start the container even while the NAS is offline and the automount
connects once it is back.

| Service | Volume | `device` (host automount) | Container path |
|---------|--------|---------------------------|----------------|
| Jellyfin | `jellyfin-media` | `/mnt/nas/media` | `/data/media` |
| JDownloader | `jdownloader-output` | `/mnt/nas/media` | `/output` |
| Navidrome | `navidrome-media` | `/mnt/nas/media` | `/music` (ro) |
| LazyBackup | `lazybackup-backups` | `/mnt/nas/archive/homelab` | `/backups`, `/app/backups` |
