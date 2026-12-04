# The official image ships rsync/ssh/git but no Docker CLI. Add it so LazyBackup
# can list and pack local Docker volumes through the mounted Docker socket.
FROM ghcr.io/ceneka/lazybackup:latest

RUN apk add --no-cache docker-cli
