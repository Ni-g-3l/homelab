# 🏠 Homelab - navidrome [![Copier](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/copier-org/copier/master/img/badge/badge-grayscale-inverted-border-orange.json)](https://github.com/copier-org/copier)

This repository contains all of the code used to configure navidrome. You can naviguate throught directories and check how it works.

## SSO with Authelia

Navidrome's externalized authentication is enabled via `ND_EXTAUTH_USERHEADER=Remote-User` and `ND_EXTAUTH_TRUSTEDSOURCES=172.18.0.9/32` (Caddy's IP on `homelab_network_proxy`). Caddy's `authelia` / `authelia_private` imports strip any client-supplied `Remote-*` headers and set `Remote-User` from Authelia, so the browser signs in once and Navidrome auto-creates/logs in the matching user (first login via the web UI creates the account; `admin_auth` was promoted to admin).

Subsonic/native music apps don't follow Authelia's browser redirect, so Caddy's `authelia_navidrome` snippet bypasses `forward_auth` for `/rest/*` (per [Navidrome's ExtAuth docs](https://www.navidrome.org/docs/usage/integration/authentication/)). Those apps log in with Navidrome's own credentials/token, while the browser UI still gets Authelia SSO via `Remote-User`.

## Volumes

- `./config:/data` - Navidrome database and configuration
- `navidrome-media:/music:ro` - Music library (named volume bound to the host NFS automount `/mnt/nas/media`, see [storage docs](../../hardware/storage.md))

## Ownership and backups

Navidrome 0.65+ no longer honours the `PUID`/`GUID` variables and runs as root
by default, which creates `0600`/`0640` files in the bind-mounted `config/`
directory. The container is therefore pinned to the host user with
`user: "1000:1000"` so everything written to `config/` stays readable by
LazyBackup's rsync job (which connects as `nig3l`/uid 1000). Keep the ownership
of that directory at `1000:1000` when restoring or rebuilding it.

## Usage

### Start navidrome

```bash
make
```

### Update navidrome

```bash
make update
```

## 🤹 Authors / Contributers / Attributions

* **Ni-g-3l** - *Main Developer* - [Github](https://github.com/Ni-g-3l/)

## 📃 License

This project is licensed under the MIT License - see the [LICENSE.md](LICENSE) file for details.

## 👏 Acknowledgments

* **Billie Thompson** - *README & Contribution Templates* - [PurpleBooth](https://github.com/PurpleBooth)