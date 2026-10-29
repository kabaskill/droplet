import { refreshKeycloakToken } from "@/features/auth/keycloak"
import { useAuthStore } from "@/features/auth/auth-store"

export const WATER_VIEW_VERSION = "water-weather/3"

export type Evidence = {
  quality: "unknown" | "provisional" | "validated"
  revised: boolean
  revisionId: string
}
export type ScalarReading = {
  status: "current" | "stale" | "unavailable"
  value: number | null
  observedAt: string | null
  station: Station | null
  source: { name: string; url: string } | null
  evidence: Evidence | null
}
export type Finding = {
  code:
    | "gauge.reading"
    | "gauge.reference_comparison"
    | "gauge.change"
    | "weather.precipitation_window"
    | "weather.temperature"
  params: {
    referenceCode?: string
    referenceCm?: number
    differenceCm?: number
    deltaCm?: number
    elapsedHours?: number
  }
  evidenceRefs: Evidence[]
}
export type GaugeOption = {
  id: string
  name: string
  waterBody: string
  distanceKm: number
}

export type Station = {
  id: string
  name: string
  latitude: number
  longitude: number
  waterBody?: string
}
export type WaterRegion = {
  discoveryRegion: { id: string; name: string; code: string }
  temperature: ScalarReading
  discharge: ScalarReading
  overviewFindings: Finding[]
  findings: Finding[]
  notices: {
    code: string
    params: { topic: string; lastSuccess?: string | null }
  }[]
  water: {
    status: "current" | "stale" | "unavailable"
    levelCm: number | null
    observedAt: string | null
    condition: "low" | "normal" | "high" | "unknown"
    station: Station | null
    source: { name: string; url: string } | null
    tidal?: boolean
    evidence?: Evidence | null
    references?: {
      shortname: string
      value: number
      unit: string
      timespanStart?: string | null
      timespanEnd?: string | null
    }[]
    meanComparison?: {
      meanCm: number
      differenceCm: number
      periodStart: string | null
      periodEnd: string | null
    } | null
  }
  rainfall: {
    evidence?: Evidence | null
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
  temperature: ScalarHistoryPoint[]
  discharge: ScalarHistoryPoint[]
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
export type ScalarHistoryPoint = {
  observedAt: string
  value: number
  seriesId: string
  station: Station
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
