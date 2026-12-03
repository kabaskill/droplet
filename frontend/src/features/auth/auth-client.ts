import { createAuthClient } from "better-auth/react"
import { adminClient, jwtClient } from "better-auth/client/plugins"

import type { LoginIntent } from "./types"

// Same-origin cookies belong to Better Auth; API JWTs stay in memory.
export const authClient = createAuthClient({
  basePath: "/auth",
  plugins: [jwtClient(), adminClient()],
})
let accessToken: { value: string; validUntil: number } | null = null
let refreshing: Promise<string | null> | null = null
let tokenGeneration = 0

export function clearAccessToken() {
  tokenGeneration++
  accessToken = null
  refreshing = null
}

export async function refreshAccessToken() {
  if (accessToken && accessToken.validUntil > Date.now())
    return accessToken.value
  const generation = tokenGeneration
  refreshing ??= authClient
    .token()
    .then(({ data, error }) => {
      if (generation !== tokenGeneration) return null
      if (error || !data?.token) {
        accessToken = null
        return null
      }
      accessToken = { value: data.token, validUntil: Date.now() + 4 * 60_000 }
      return data.token
    })
    .finally(() => {
      if (generation === tokenGeneration) refreshing = null
    })
  return refreshing
}

export async function readSession() {
  const { data, error } = await authClient.getSession({
    query: { disableCookieCache: true },
  })
  if (error) throw new Error("Session unavailable")
  if (!data) {
    clearAccessToken()
    return { token: null, user: null, pendingSave: null }
  }
  const token = await refreshAccessToken()
  if (!token) throw new Error("API token unavailable")
  return {
    token,
    user: {
      subject: data.user.id,
      name: data.user.name,
      email: data.user.email,
      role: data.user.role ?? "user",
    },
    pendingSave: null,
  }
}

export async function signOut() {
  const { error } = await authClient.signOut()
  if (error) throw new Error("Sign-out failed")
  clearAccessToken()
}

export async function signedInSession(intent?: LoginIntent) {
  clearAccessToken()
  const session = await readSession()
  if (!session.user) throw new Error("Sign-in failed")
  return { ...session, pendingSave: intent?.savePlace ?? null }
}
