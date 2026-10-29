# React + TypeScript + Vite + shadcn/ui

Droplet's active measured-water frontend uses React, TypeScript, Vite and shadcn/ui. See [local Podman development](../docs/local-development.md) for startup and checks, and [localization](../docs/localization.md) for English/German messages, formatting and authentication boundaries. New interface text must include both languages. Checkpoint 2 is locally verified; checkpoint 3 has not started.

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
