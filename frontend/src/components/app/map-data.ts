import type { Location, NearbyStation, Topic } from "@/services/discovery-api"

export type MapBounds = [number, number, number, number]
export type MapView = { bounds: MapBounds; zoom: number }
export type MapPlaces = { places: Location[]; truncated: boolean }
export type MapTopic = Topic | "all"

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
