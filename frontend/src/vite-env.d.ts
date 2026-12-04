/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
  readonly VITE_AUTH_MODE?: "demo" | "better-auth"
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
