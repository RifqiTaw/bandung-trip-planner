# Production image: build the Vite app, then serve it with nginx (which also proxies /api to the backend).
# Development does not use this file; docker-compose.yml runs the Vite dev server instead.

FROM node:22-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

# Map tiles are chosen at build time (see RouteMap.tsx). The default is the public OpenStreetMap server,
# which is not meant for real traffic: pass a provider you have a key for.
ARG VITE_TILE_URL
ARG VITE_TILE_ATTRIBUTION
COPY . .
RUN npm run build


# The unprivileged variant runs as a normal user and listens on 8080.
FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY security-headers.conf /etc/nginx/security-headers.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
