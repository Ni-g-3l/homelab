# Homelab - Memos

Open source, lightweight note-taking service. Easily capture and share your thoughts.

## Usage

### Start Memos

```bash
task up
```

### Update Memos

```bash
task update
```

## SSO with Authelia

Memos 26.11.3 uses [declarative configuration](https://usememos.com/docs/configuration/declarative-configuration) from `config/sso.json` (mounted read-only at `/etc/memos/config`), so the OAuth2 provider and admin link are managed in git:

- Provider: `identity-providers/authelia` (`OAUTH2`, title **Authelia**) pointing at `https://auth.casalab.cloud/api/oidc/{authorization,token,userinfo}` with client ID `memos` and scopes `openid profile email`.
- Callback: `https://notes.casalab.cloud/auth/callback` (matches `MEMOS_INSTANCE_URL` and the `memos` client in [Authelia](../authelia/config/configuration.yml)).
- Field mapping: `preferred_username` → identifier, `name` → display name, `email` → email.
- `generalSetting.disallowUserRegistration: false` so first-time Authelia users get a Memos account automatically.
- `admin_auth` (Authelia) is linked to `admin-memos` (Memos `ADMIN`) so you keep admin rights when signing in with SSO.

The plaintext client secret is referenced as `${env:MEMOS_OIDC_CLIENT_SECRET}` and lives in `.env` (gitignored; generated alongside Authelia's other OIDC secrets in `services/authelia/storage/oidc-clients.txt`). Password sign-in remains enabled as a fallback.

To review changes to `config/sso.json` before applying:

```bash
docker compose run --rm memos config validate
docker compose run --rm memos config plan
docker compose up -d --force-recreate
```

## Environment

| Variable | Description |
|---|---|
| `MEMOS_INSTANCE_URL` | Public URL (`https://notes.casalab.cloud`), also fixes the SSO callback host |
| `MEMOS_OIDC_CLIENT_SECRET` | Plaintext secret of the `memos` OIDC client in Authelia |

## Access

- `https://notes.casalab.cloud` (public, Authelia 2FA) or `https://notes.lan.casalab.cloud` (LAN/VPN only)
- Sign in with **Authelia** on the Memos login page.

## Volumes

| Mount | Purpose |
|---|---|
| `storage/data` | SQLite database and uploaded assets |
| `config` → `/etc/memos/config:ro` | Declarative SSO configuration (`sso.json`) |
