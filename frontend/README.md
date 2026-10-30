# React + TypeScript + Vite + shadcn/ui

Droplet's active measured-water frontend uses React, TypeScript, Vite and shadcn/ui. See [local Podman development](../docs/local-development.md) for startup and checks, and [localization](../docs/localization.md) for English/German messages, formatting and authentication boundaries. New interface text must include both languages. Checkpoints 1–5 are locally verified; implementation stops before checkpoint 6a. The MapLibre/PMTiles map, BKG locality search and PostGIS station matching are documented in [map discovery](../docs/map-discovery.md). Install with `bun install --frozen-lockfile`; `bun.lock` is authoritative.

## Adding components

To add components to your app, run the following command:

```bash
npx shadcn@latest add button
```

This will place the ui components in the `src/components` directory.

## Using components

To use the components in your app, import them as follows:

```tsx
import { Button } from "@/components/ui/button"
```
