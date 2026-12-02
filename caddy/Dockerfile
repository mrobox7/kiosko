# syntax=docker/dockerfile:1
# Caddy with the built kiosk page inside. The page comes from the `web` image (web/Dockerfile),
# which docker-compose.yml passes in as the build context named `site`.
FROM caddy:2-alpine
COPY --from=site / /srv
COPY Caddyfile /etc/caddy/Caddyfile
