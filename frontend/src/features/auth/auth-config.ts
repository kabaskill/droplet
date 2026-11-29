export const socialProviders = ["google", "github"] as const
export type SocialProvider = (typeof socialProviders)[number]

export type AuthMode = "demo" | "keycloak"

export type AuthConfig = {
  authMode: AuthMode
  clientId: string
  providers: SocialProvider[]
  realm: string
  url: string
}

export async function fetchAuthConfig() {
  const response = await fetch("/api/auth/config", {
    headers: {
      Accept: "application/json",
    },
  })

  if (!response.ok) {
    throw new Error(`Auth config returned ${response.status}`)
  }

  return normalizeAuthConfig(await response.json())
}

function normalizeAuthConfig(payload: unknown): AuthConfig {
  if (!payload || typeof payload !== "object") {
    throw new Error("Invalid authentication configuration")
  }

  const config = payload as Partial<Record<keyof AuthConfig, unknown>>

  if (config.authMode !== "demo" && config.authMode !== "keycloak") {
    throw new Error("Invalid authentication mode")
  }
  const url = stringValue(config.url)
  if (!["http:", "https:"].includes(new URL(url).protocol)) {
    throw new Error("Invalid authentication URL")
  }

  return {
    authMode: config.authMode,
    clientId: stringValue(config.clientId),
    providers: socialProviders.filter(
      (provider) =>
        Array.isArray(config.providers) && config.providers.includes(provider)
    ),
    realm: stringValue(config.realm),
    url: url,
  }
}

function stringValue(value: unknown) {
  if (typeof value !== "string" || !value.trim()) {
    throw new Error("Missing authentication setting")
  }
  return value
}
