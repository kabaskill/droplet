import type { Geometry } from "geojson"
import type { Evidence } from "./water-api"
export type Topic = "water" | "discharge" | "rainfall" | "temperature" | "air"
export type CityStatus =
  | "low"
  | "normal"
  | "high"
  | "good"
  | "moderate"
  | "poor"
  | "unknown"
  | "stale"
  | "missing"
export type Location = {
  summary?: {
    kind: CityStatus
    topic: Topic
    stationId: string | null
    stationName: string | null
    observedAt: string | null
  }
  id: string
  name: string
  municipality: string
  district: string
  state: string
  longitude: number
  latitude: number
  active: boolean
}
export function placeContext(
  place: Pick<Partial<Location>, "name" | "municipality" | "district" | "state">
) {
  return [...new Set([place.municipality, place.district, place.state])]
    .filter((value) => value && value !== place.name)
    .join(" · ")
}

export type Reading = {
  value: number
  unit: string
  observedAt: string
  windowStart: string | null
  status: string
  sourceUrl: string
  ageMinutes: number
  evidence: Evidence
  condition: string | null
  incomplete?: boolean
  pollutants?: Record<
    string,
    {
      value: number
      unit: string
      observedAt: string
      windowStart: string
      quality: string
      status: string
      index: number
    }
  >
}
export type NearbyStation = {
  id: string
  name: string
  source: string
  river: string | null
  longitude: number
  latitude: number
  distanceKm: number | null
  inArea: boolean | null
  relation?: string
  hydrology?: string
  metadata?: { setting?: string; stationType?: string }
  products: Topic[]
  readings: Partial<Record<Topic, Reading>>
}
export type Discovery = {
  place: Location
  boundary: Geometry | null
  stations: NearbyStation[]
  topics: Record<
    Topic,
    { radiusKm: number; stationIds: string[]; primaryId: string | null }
  >
  representative: false
  meta?: {
    providerChecks?: Record<
      string,
      { startedAt: string; finishedAt: string | null; status: string }
    >
    source?: {
      status: string
      lastAttempt: string | null
      lastSuccess: string | null
    } | null
  }
}
export async function discoveryRequest<T>(
  path: string,
  signal?: AbortSignal
): Promise<T> {
  const r = await fetch(`/api/discovery${path}`, { signal })
  if (!r.ok) throw new Error("discovery_unavailable")
  return r.json()
}

export function cityOverviewQuery(place: string) {
  return {
    queryKey: ["city-discovery", place, "overview"],
    queryFn: ({ signal }: { signal: AbortSignal }) =>
      discoveryRequest<Discovery>(
        `/locations/${encodeURIComponent(place)}?topic=all`,
        signal
      ),
  }
}

export function stationQuery(station: string) {
  return {
    queryKey: ["discovery-station", station],
    queryFn: ({ signal }: { signal: AbortSignal }) =>
      discoveryRequest<{ station: NearbyStation }>(
        `/stations/${encodeURIComponent(station)}`,
        signal
      ),
  }
}
