# Droplet frontend

The React application uses Vite+, TypeScript, shadcn/ui, MapLibre and PMTiles. Choose a place, select a measurement and open a station to view its history, coverage and sources. The Trends route uses the generated client for the public environmental API.

```sh
bun install --frozen-lockfile
vp dev
bun run lint
bun run typecheck
bun run test:i18n
bun run test:history
bun run test:auth
bun run build
```

The development proxy sends `/api` requests to `VITE_API_PROXY_TARGET` and `/auth` requests to `VITE_AUTH_PROXY_TARGET`. Use the [local development guide](../docs/local-development.md) to start a backend with PostGIS and Better Auth. Regenerate the types after public API changes using the [API guide](../docs/api.md). Add interface text in both English and German.

No frontend `.env` is required. Auth configuration comes from `/api/auth/config`; see [configuration](../docs/configuration.md).
