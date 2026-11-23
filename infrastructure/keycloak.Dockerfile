FROM docker.io/library/node:24-bookworm-slim AS theme
RUN apt-get update && apt-get install -y --no-install-recommends maven && rm -rf /var/lib/apt/lists/*
RUN npm install --global bun@1.4.5
WORKDIR /app
COPY frontend/package.json frontend/bun.lock ./
RUN bun install --frozen-lockfile
COPY frontend/theme/package.json frontend/theme/bun.lock ./theme/
RUN cd theme && bun install --frozen-lockfile
COPY frontend/tsconfig.json frontend/tsconfig.app.json frontend/tsconfig.node.json ./
COPY frontend/src ./src
COPY frontend/theme ./theme
RUN cd theme && bun run build

FROM quay.io/keycloak/keycloak:26.2
COPY --from=theme /app/theme/dist_keycloak/droplet-login.jar /opt/keycloak/providers/droplet-login.jar
