# 🏠 Homelab - Beszel

Lightweight server monitoring dashboard with agent support.

## SSO with Authelia

The `users` PocketBase collection has an `oidc` provider named **Authelia** configured (client ID `beszel`, PKCE S256, endpoints on `https://auth.casalab.cloud`, secret stored in Beszel's DB). `USER_CREATION=true` and `OAUTH_DISABLE_POPUP=true` are set in `docker-compose.yml`, and the collection's `createRule` (`@request.context = 'oauth2'`) lets first-time Authelia users be created automatically. The login page shows an **Authelia** button; password login remains enabled as fallback.

The corresponding `beszel` OIDC client in [Authelia](../authelia/config/configuration.yml) uses `client_secret_basic`, `authorization_policy: two_factor`, and allows both `https://monitoring.casalab.cloud/api/oauth2-redirect` (popup flow) and `https://monitoring.casalab.cloud/` (used with `OAUTH_DISABLE_POPUP=true`), plus their `.lan.` equivalents.

## Configuration

### Environment Variables

| Variable | Description |
|----------|-------------|
| `SERVICE_HOSTNAME` | Hostname for the Beszel server |
| `SERVICE_NAME` | Container name |
| `SERVICE_AGENT_HOSTNAME` | Hostname for the Beszel agent |
| `SERVICE_AGENT_NAME` | Agent container name |
| `SERVICE_AGENT_PORT` | Agent port |
| `SERVICE_AGENT_KEY` | Agent authentication key |

## Services

- **Beszel**: Main monitoring server (ports handled by reverse proxy)
- **Beszel Agent**: Docker monitoring agent on each host

## Volumes

- `./storage/data:/beszel_data` - Beszel data storage

## Usage

```bash
# Start services
task up

# Stop services
task down

# Update services
task update
```