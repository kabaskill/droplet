FROM docker.io/library/node:24-bookworm-slim AS builder

RUN npm install --global bun@1.4.5

WORKDIR /app

COPY frontend/package.json frontend/bun.lock ./
RUN bun install --frozen-lockfile

COPY frontend/index.html frontend/tsconfig.app.json frontend/tsconfig.json frontend/tsconfig.node.json frontend/vite.config.ts frontend/components.json ./
COPY frontend/public ./public
COPY frontend/src ./src

RUN bun run build

FROM docker.io/library/caddy:2-alpine

COPY deploy/jarvis/frontend.Caddyfile /etc/caddy/Caddyfile
COPY --from=builder /app/dist /srv

EXPOSE 8080
