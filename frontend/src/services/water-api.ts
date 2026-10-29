import { refreshKeycloakToken } from "@/features/auth/keycloak"
import { useAuthStore } from "@/features/auth/auth-store"

export const WATER_VIEW_VERSION = "water-compatible/2"

export type Station = {
  id: string
  name: string
  latitude: number
  longitude: number
  waterBody?: string
}
export type WaterRegion = {
  discoveryRegion: { id: string; name: string; code: string }
  water: {
    status: "current" | "stale" | "unavailable"
    levelCm: number | null
    observedAt: string | null
    condition: "low" | "normal" | "high" | "unknown"
    station: Station | null
    source: { name: string; url: string } | null
    tidal?: boolean
    meanComparison?: {
      meanCm: number
      differenceCm: number
      periodStart: string | null
      periodEnd: string | null
    } | null
  }
  rainfall: {
    status: "current" | "stale" | "unavailable"
    totalMm: number | null
    windowStart: string | null
    windowEnd: string | null
    station: Station | null
    source: { name: string; url: string } | null
  }
  change24h: {
    deltaCm: number
    from: string
    to: string
    elapsedHours: number
  } | null
}
export type WaterHistory = {
  interval: "hour" | "day"
  start: string
  end: string
  water: {
    bucketStart: string
    lastObservedAt: string
    lastCm: number
    minCm: number
    maxCm: number
    seriesId: string
    station: Station
  }[]
  rainfall: {
    bucketStart: string
    rainfall24hMm: number
    windowStart: string
    windowEnd: string
    station: Station
  }[]
}
export type SavedPlace = { regionId: string; isDefault: boolean }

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
