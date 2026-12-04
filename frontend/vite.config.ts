import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig, lazyPlugins } from "vite-plus"

export default defineConfig({
  lint: {
    plugins: ["oxc", "typescript", "react"],
    env: { browser: true, node: true },
    ignorePatterns: ["dist", "src/services/generated-schema.d.ts"],
    rules: {
      "typescript/no-explicit-any": "error",
      "react/rules-of-hooks": "error",
      "react/exhaustive-deps": "warn",
    },
  },
  fmt: {
    endOfLine: "lf",
    semi: false,
    tabWidth: 2,
    trailingComma: "es5",
    printWidth: 80,
    sortPackageJson: false,
    sortTailwindcss: { stylesheet: "src/index.css", functions: ["cn", "cva"] },
    ignorePatterns: ["src/services/generated-schema.d.ts"],
  },
  plugins: lazyPlugins(() => [
    react({ babel: { plugins: ["babel-plugin-react-compiler"] } }),
    tailwindcss(),
  ]),
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "./src") },
  },
  server: {
    proxy: {
      "/auth": process.env.VITE_AUTH_PROXY_TARGET ?? "http://127.0.0.1:13000",
      "/api": process.env.VITE_API_PROXY_TARGET ?? "http://127.0.0.1:15000",
    },
  },
})
