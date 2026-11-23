import { layers, namedFlavor } from "@protomaps/basemaps"
import type { LngLatBoundsLike } from "maplibre-gl"

export const GERMANY_BOUNDS: LngLatBoundsLike = [
  [5.8, 47.2],
  [15.1, 55.1],
]

// A quiet geographic context: waterways and towns, without roads, POIs or land-use clutter.
export function stationBasemap(locale: string, dark: boolean) {
  const land = dark ? "#182625" : "#f3f5f4"
  const water = dark ? "#244c60" : "#c4dce1"
  const river = dark ? "#5493aa" : "#a5cbd3"
  const boundary = dark ? "#48615c" : "#cbd5d1"
  const label = dark ? "#b1c7c0" : "#65766e"
  const keep = new Set([
    "background",
    "earth",
    "water",
    "water_stream",
    "water_river",
    "boundaries_country",
    "boundaries",
    "places_locality",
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
