# Droplet frontend

The React application uses Vite+, TypeScript, shadcn/ui, MapLibre and PMTiles. Choose a place, select a measurement and open a station to view its history, coverage and sources. The detail panel uses the generated client for the public environmental API.

```sh
bun install --frozen-lockfile
vp dev
vp check
bun run typecheck
bun run test:i18n
vp build
```

The development proxy sends `/api` requests to `VITE_API_PROXY_TARGET`. Use the [local development guide](../docs/local-development.md) to start a backend with PostGIS and Keycloak. Regenerate the types after public API changes using the [API guide](../docs/api.md). Add interface text in both English and German.
