import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { keycloakify } from "keycloakify/vite-plugin"
import { defineConfig } from "vite"

export default defineConfig({
  esbuild: { jsx: "automatic" },
  plugins: [
    react(),
    tailwindcss(),
    keycloakify({
      themeName: "droplet",
      accountThemeImplementation: "none",
      keycloakVersionTargets: {
        "22-to-25": false,
        "all-other-versions": "droplet-login.jar",
      },
    }),
  ],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "../src") } },
})
