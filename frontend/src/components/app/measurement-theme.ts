import type { NearbyStation, Topic } from "@/services/discovery-api"
import type { Pollutant } from "@/services/measurement-topics"

// CSS owns the light/dark values; components and the WebGL map share these tokens.
export const measurementColorTokens = {
  water: "--measurement-water",
  discharge: "--measurement-discharge",
  rainfall: "--measurement-rainfall",
  temperature: "--measurement-temperature",
  air: "--measurement-air",
  pm25: "--measurement-air",
  pm10: "--measurement-pm10",
  no2: "--measurement-no2",
  o3: "--measurement-o3",
  mixed: "--measurement-mixed",
} as const
export type MeasurementTheme = keyof typeof measurementColorTokens

export function measurementTheme(
  topic: Topic,
  pollutant?: Pollutant
): MeasurementTheme {
  return topic === "air" ? (pollutant ?? "air") : topic
}

export function stationMeasurement(
  station: NearbyStation,
  topic: Topic | "all"
): MeasurementTheme {
  if (topic !== "all") return topic
  const products = [...new Set(station.products)]
  return products.length === 1 ? products[0] : "mixed"
}

export function measurementColors(
  element: Element
): Record<MeasurementTheme, string> {
  const style = getComputedStyle(element)
  return Object.fromEntries(
    Object.entries(measurementColorTokens).map(([id, token]) => [
      id,
      style.getPropertyValue(token).trim(),
    ])
  ) as Record<MeasurementTheme, string>
}
