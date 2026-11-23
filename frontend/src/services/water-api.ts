import { refreshKeycloakToken } from "@/features/auth/keycloak"
import { useAuthStore } from "@/features/auth/auth-store"

export const WATER_VIEW_VERSION = "water-weather/3"

export type Evidence = {
  quality: "unknown" | "provisional" | "validated"
  revised: boolean
  revisionId: string
}
export type SavedPlace = {
  regionId: string
  isDefault: boolean
  name?: string
  municipality?: string
  district?: string
  state?: string
}

export class WaterApiError extends Error {
  readonly status: number
  readonly code: string
  constructor(status: number, code: string) {
    super(code)
    this.code = code
    this.status = status
  }
}

export async function waterRequest<T>(
  path: string,
  privateRequest = false,
  init?: RequestInit,
  signal?: AbortSignal
): Promise<T> {
  const headers = new Headers({ Accept: "application/json", ...init?.headers })
  if (privateRequest) {
    const auth = useAuthStore.getState()
    let token = auth.token
    if (auth.mode === "keycloak") {
      try {
        token = await refreshKeycloakToken()
      } catch {
        token = null
      }
    }
    if (!token) {
      auth.rejectSession("sessionExpired")
      throw new WaterApiError(401, "unauthenticated")
    }
    headers.set("Authorization", `Bearer ${token}`)
  }
  if (init?.body) headers.set("Content-Type", "application/json")
  const response = await fetch(
    `${import.meta.env.VITE_API_BASE_URL ?? "/api"}/water${path}`,
    { ...init, headers, signal, cache: "no-store" }
  )
  if (!response.ok) {
    if (response.status === 401 && privateRequest)
      useAuthStore.getState().rejectSession("sessionExpired")
    throw new WaterApiError(
      response.status,
      response.status === 401 ? "unauthenticated" : "observations_unavailable"
    )
  }
  return response.json() as Promise<T>
}
