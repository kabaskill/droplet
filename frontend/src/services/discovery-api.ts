import type { Evidence } from "./water-api"
export type Topic = "water" | "discharge" | "rainfall" | "temperature"
export type Location = {
  id: string
  name: string
  municipality: string
  district: string
  state: string
  longitude: number
  latitude: number
  active: boolean
}
export type Reading = {
  value: number
  unit: string
  observedAt: string
  windowStart: string | null
  status: string
  sourceUrl: string
  evidence: Evidence
  condition: string | null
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
  products: Topic[]
  readings: Partial<Record<Topic, Reading>>
}
export type Discovery = {
  place: Location
  boundary: GeoJSON.Geometry | null
  stations: NearbyStation[]
  highlightedId: string | null
  radiusKm: number
}
export async function discoveryRequest<T>(
  path: string,
  signal?: AbortSignal
): Promise<T> {
  const r = await fetch(`/api/discovery${path}`, { signal })
  if (!r.ok) throw new Error("discovery_unavailable")
  return r.json()
}
