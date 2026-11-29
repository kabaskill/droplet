import { layers, namedFlavor } from "@protomaps/basemaps"
import type { LngLatBoundsLike } from "maplibre-gl"

export const GERMANY_BOUNDS: LngLatBoundsLike = [
  [5.8, 47.2],
  [15.1, 55.1],
]

export function mapSurfaceColors(dark: boolean) {
  return {
    land: dark ? "#292e35" : "#f3f5f4",
    water: dark ? "#354f60" : "#c4dce1",
    river: dark ? "#7aafc5" : "#a5cbd3",
    boundary: dark ? "#727c89" : "#cbd5d1",
    label: dark ? "#c5cbd3" : "#65766e",
  }
}

// Quiet geographic context: waterways and towns, without roads or POIs.
export function stationBasemap(locale: string, dark: boolean) {
  const { land, water, river, boundary, label } = mapSurfaceColors(dark)
  const keep = new Set([
    "background",
    "earth",
    "water",
    "water_stream",
    "water_river",
    "boundaries_country",
    "boundaries",
  ])
  return layers("basemap", namedFlavor(dark ? "dark" : "light"), {
    lang: locale,
  })
    .filter((layer) => keep.has(layer.id))
    .map((layer) => {
      if (layer.type === "background")
        return { ...layer, paint: { "background-color": land } }
      if (layer.type === "fill")
        return {
          ...layer,
          paint: { "fill-color": layer.id === "water" ? water : land },
        }
      if (layer.type === "line")
        return {
          ...layer,
          paint: {
            ...layer.paint,
            "line-color": layer.id.startsWith("water") ? river : boundary,
            "line-opacity": 0.7,
          },
        }
      if (layer.type === "symbol")
        return {
          ...layer,
          minzoom: 6,
          paint: {
            ...layer.paint,
            "text-color": label,
            "text-halo-color": land,
            "text-halo-width": 2,
          },
        }
      return layer
    })
}
