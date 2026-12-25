# 🏠 Homelab - Jellyfin

Free software media system for streaming movies, TV shows, music, and more.

## SSO with Authelia

The [SSO-Auth plugin](https://github.com/9p4/jellyfin-plugin-sso) (`SSO-Auth 4.0.0.4`) is installed in `config/plugins/SSO-Authentication/` and configured in `config/plugins/configurations/SSO-Auth.xml` (gitignored, contains the plaintext OIDC client secret).

- Provider key: `authelia`, endpoint `https://auth.casalab.cloud`, client ID `jellyfin`.
- Callback: `https://player.casalab.cloud/sso/OID/redirect/authelia` (also `/sso/OID/r/authelia` and the `media-station.casalab.cloud` equivalents are registered in Authelia).
- Role claim: `groups`; `admins` → Jellyfin administrator, `users`/`admins` → Jellyfin user; all media folders enabled.
- `client_secret_post` at the token endpoint with `<DisablePushedAuthorization>true</DisablePushedAuthorization>` in `SSO-Auth.xml` (the plugin uses `client_secret_basic` for PAR but `client_secret_post` for token redemption, and Authelia allows one auth method per client). Password login remains enabled as a fallback.
- The plugin does **not** inject a login button itself: `config/config/branding.xml` sets `LoginDisclaimer` to a form button **Sign in with Authelia** pointing at `https://player.casalab.cloud/sso/OID/start/authelia` (plus `CustomCss` for `.loginDisclaimer`). Jellyfin 12.4 sanitizes this HTML with DOMPurify, which allows `form[action]` and `button`.

Native Jellyfin apps do not handle browser-based OIDC redirects; use the web UI at `https://player.casalab.cloud` for SSO.

## Configuration

### Environment Variables

| Variable | Description |
|----------|-------------|
| `SERVICE_HOSTNAME` | Container hostname |
| `SERVICE_NAME` | Container name |

## Volumes

- `jellyfin-media:/data/media` - Media files (named volume bound to the host NFS automount `/mnt/nas/media`, see [storage docs](../../hardware/storage.md))
- `./storage/cache:/cache` - Transcoding cache
- `./config:/config` - Application configuration

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service
task update
```