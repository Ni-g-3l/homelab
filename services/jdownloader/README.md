# 🏠 Homelab - JDownloader

Download manager for file hosting sites.

## Configuration

### Environment Variables

| Variable | Description |
|----------|-------------|
| `SERVICE_HOSTNAME` | Container hostname |
| `SERVICE_NAME` | Container name |

## Volumes

- `./storage/config:/config` - Configuration storage
- `jdownloader-output:/output` - Download output (named volume bound to the host NFS automount `/mnt/nas/media`, see [storage docs](../../hardware/storage.md))

## Usage

```bash
# Start service
task up

# Stop service
task down

# Update service
task update
```