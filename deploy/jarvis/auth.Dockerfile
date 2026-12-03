FROM docker.io/library/node:24-bookworm-slim AS dependencies
RUN npm install --global bun@1.4.5
WORKDIR /app
COPY auth/package.json auth/bun.lock ./
RUN bun install --frozen-lockfile --production

FROM docker.io/library/node:24-bookworm-slim
ENV NODE_ENV=production HOST=0.0.0.0 PORT=13000
WORKDIR /app
COPY --from=dependencies /app/node_modules ./node_modules
COPY auth/package.json ./
COPY auth/src ./src
USER node
EXPOSE 13000
CMD ["node", "src/server.ts"]
