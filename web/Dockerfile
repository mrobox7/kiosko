# syntax=docker/dockerfile:1
# The kiosk page, built to static files. The final image holds ONLY the built site (at /), so
# Caddy can serve it later, for example:  COPY --from=<this image> / /usr/share/caddy
# To get the files out:  docker build --output type=local,dest=./site web

# ---- build --------------------------------------------------------------------------------------
FROM node:24-slim AS build
RUN mkdir /web && chown node:node /web
USER node
WORKDIR /web
# Dependencies first, from the lockfile, so editing source does not reinstall them.
COPY --chown=node:node package.json package-lock.json ./
RUN --mount=type=cache,target=/home/node/.npm,uid=1000,gid=1000 npm ci
COPY --chown=node:node . .
RUN npm run build

# ---- the site only ------------------------------------------------------------------------------
FROM scratch
COPY --from=build /web/dist /
