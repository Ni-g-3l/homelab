# Caddy with caddy-docker-proxy (label-driven config) + caddy-l4 (TCP proxy for SSH).
FROM caddy:2.11.7-builder-alpine AS builder
RUN xcaddy build \
    --with github.com/lucaslorentz/caddy-docker-proxy/v2@v2.13.1 \
    --with github.com/mholt/caddy-l4@v0.1.3

FROM caddy:2.11.7-alpine
COPY --from=builder /usr/bin/caddy /usr/bin/caddy
