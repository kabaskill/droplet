import type { Location, NearbyStation, Topic } from "@/services/discovery-api"

export type MapBounds = [number, number, number, number]
export type MapView = { bounds: MapBounds; zoom: number }
export type MapPlaces = { places: Location[]; truncated: boolean }
export type MapTopic = Topic | "all"

export const stationColors = {
  pegelonline: "#196b91",
  dwd: "#16806d",
  uba: "#79649e",
}

export function stationColor(station: NearbyStation) {
  return (
    stationColors[station.source as keyof typeof stationColors] ?? "#65766e"
  )
}

export function matchesTopic(station: NearbyStation, topic: MapTopic) {
  return topic === "all" || station.products.includes(topic)
}

export function boundsKey(bounds: MapBounds) {
  return bounds.map((value) => value.toFixed(4)).join(",")
}

export type MapStations = {
  stations: NearbyStation[]
  truncated: boolean
  limit: number
}

export function inBounds(station: NearbyStation, bounds: MapBounds) {
  return (
    station.longitude >= bounds[0] &&
    station.longitude <= bounds[2] &&
    station.latitude >= bounds[1] &&
    station.latitude <= bounds[3]
  )
}
