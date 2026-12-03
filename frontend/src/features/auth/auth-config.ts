export type AuthMode = "demo" | "better-auth"
export type AuthConfig = {
  authMode: AuthMode
  url: string
  emailEnabled: boolean
}

export async function fetchAuthConfig(): Promise<AuthConfig> {
  const response = await fetch("/api/auth/config", {
    headers: { Accept: "application/json" },
    cache: "no-store",
  })
  if (!response.ok) throw new Error(`Auth config returned ${response.status}`)
  const config: unknown = await response.json()
  if (!config || typeof config !== "object")
    throw new Error("Invalid authentication configuration")
  const value = config as Partial<AuthConfig>
  if (
    (value.authMode !== "demo" && value.authMode !== "better-auth") ||
    value.url !== "/auth" ||
    typeof value.emailEnabled !== "boolean"
  )
    throw new Error("Invalid authentication configuration")
  return {
    authMode: value.authMode,
    url: value.url,
    emailEnabled: value.emailEnabled,
  }
}
