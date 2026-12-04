import { useTheme } from "@/components/theme-provider"
import { useEffect, useMemo, useRef, useState } from "react"
import { formatters } from "@/i18n/core"
import { useI18n } from "@/i18n/use-i18n"
import type {
  Discovery,
  Location,
  NearbyStation,
} from "@/services/discovery-api"
import * as maplibregl from "maplibre-gl"
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url"
import type { GeoJSONSource } from "maplibre-gl"
import { Protocol } from "pmtiles"
import { GERMANY_BOUNDS, mapSurfaceColors, stationBasemap } from "./map-style"
import { airClassKeys } from "./discovery-topics"
import "maplibre-gl/dist/maplibre-gl.css"
import { type MapView, type MapTopic } from "./map-data"
import { measurementColors, stationMeasurement } from "./measurement-theme"
maplibregl.setWorkerUrl(workerUrl)
const protocol = new Protocol()
maplibregl.addProtocol("pmtiles", protocol.tile)
export function useDiscoveryMap({
  selected,
  city,
  stations,
  activeId,
  labelId,
  sourceId,
  selectRef,
  places,
  placeRef,
  viewRef,
  hoverRef,
  topic,
  focusStation,
}: {
  selected: string | null
  city: { data?: Discovery }
  stations: NearbyStation[]
  activeId?: string | null
  labelId?: string
  sourceId?: string
  selectRef: React.RefObject<(id: string) => void>
  places: Location[]
  placeRef: React.RefObject<(id: string) => void>
  viewRef: React.RefObject<(view: MapView) => void>
  hoverRef: React.RefObject<(id: string | null) => void>
  topic: MapTopic
  focusStation?: NearbyStation
}) {
  const { locale } = useI18n()
  const { number, t } = useMemo(() => formatters(locale, "UTC"), [locale])
  const { resolvedTheme } = useTheme()
  const [mapError, setMapError] = useState(false)
  const [ready, setReady] = useState(false)
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const lastFlown = useRef<string | null>(null)
  const lastPlace = useRef<string | null>(null)
  useEffect(() => {
    if (!container.current) return
    let m: maplibregl.Map
    try {
      m = new maplibregl.Map({
        container: container.current,
        attributionControl: {
          customAttribution:
            '© <a href="https://www.bkg.bund.de">BKG</a> 2026 · GN250 · <a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>',
        },
        center: [10.4, 51.1],
        zoom: 5.4,
        locale:
          locale === "de"
            ? {
                "Map.Title": "Karte",
                "NavigationControl.ZoomIn": "Vergrößern",
                "NavigationControl.ZoomOut": "Verkleinern",
                "NavigationControl.ResetBearing": "Nach Norden ausrichten",
                "AttributionControl.ToggleAttribution":
                  "Quellenangaben umschalten",
              }
            : undefined,
        maxZoom: 16,
        minZoom: 4,
        maxBounds: [
          [3, 45],
          [18, 57],
        ],
        renderWorldCopies: false,
        dragRotate: false,
        pitchWithRotate: false,
        touchPitch: false,
        maxPitch: 0,
        style: {
          version: 8,
          glyphs:
            "https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf",
          sprite:
            "https://protomaps.github.io/basemaps-assets/sprites/v4/light",
          sources: {
            basemap: {
              type: "vector",
              url: `pmtiles://${location.origin}/api/discovery/basemap.pmtiles`,
              attribution:
                '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · <a href="https://protomaps.com">Protomaps</a>',
            },
          },
          layers: stationBasemap(
            locale,
            document.documentElement.classList.contains("dark")
          ),
        },
      })
    } catch {
      // Report initialization failure after the effect has completed.
      queueMicrotask(() => setMapError(true))
      return
    }
    m.touchZoomRotate.disableRotation()
    map.current = m
    m.addControl(
      new maplibregl.NavigationControl({ showCompass: false }),
      "bottom-left"
    )
    m.on("error", () => setMapError(true))
    m.on("load", () => {
      m.fitBounds(GERMANY_BOUNDS, { padding: 65, duration: 0 })
      const reportView = () => {
        const b = m.getBounds()
        viewRef.current({
          bounds: [
            Math.max(-180, b.getWest()),
            Math.max(-90, b.getSouth()),
            Math.min(180, b.getEast()),
            Math.min(90, b.getNorth()),
          ],
          zoom: m.getZoom(),
        })
      }
      m.on("moveend", reportView)
      reportView()
      m.addSource("places", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      })
      m.addLayer({
        id: "place-points",
        minzoom: 8,
        type: "circle",
        source: "places",
        paint: {
          "circle-radius": 3,
          "circle-color": ["get", "statusColor"],
          "circle-stroke-width": 1.5,
          "circle-stroke-color": "#ffffff",
        },
      })
      m.addLayer({
        id: "place-labels",
        type: "symbol",
        source: "places",
        layout: {
          "text-field": ["get", "label"],
          "text-font": ["Noto Sans Regular"],
          "text-size": 12,
          "text-offset": [0, 0.8],
          "text-anchor": "top",
          "symbol-sort-key": ["get", "rank"],
        },
        paint: {
          "text-color": ["get", "statusColor"],
          "text-halo-color": "#f3f5f4",
          "text-halo-width": 2,
        },
      })
      const placePopup = new maplibregl.Popup({
        closeButton: false,
        closeOnClick: true,
      })
      for (const layer of ["place-points", "place-labels"]) {
        m.on("click", layer, (e) => {
          if (
            m.queryRenderedFeatures(e.point, {
              layers: ["station-points", "reading-points", "station-clusters"],
            }).length
          )
            return
          const id = e.features?.[0]?.properties?.id
          if (id) placeRef.current(id)
        })
        m.on("mouseenter", layer, (event) => {
          m.getCanvas().style.cursor = "pointer"
          const feature = event.features?.[0]
          if (
            feature?.geometry.type === "Point" &&
            feature.properties?.statusText
          )
            placePopup
              .setLngLat(feature.geometry.coordinates as [number, number])
              .setText(
                `${feature.properties.name}: ${feature.properties.statusText}`
              )
              .addTo(m)
        })
        m.on("mouseleave", layer, () => {
          m.getCanvas().style.cursor = ""
          placePopup.remove()
        })
      }
      m.addSource("stations", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
        cluster: true,
        clusterRadius: 35,
        clusterMaxZoom: 8,
      })
      m.addSource("reading-stations", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      })
      m.addSource("location", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      })
      m.addLayer({
        id: "location-point",
        type: "circle",
        source: "location",
        paint: {
          "circle-color": "#183a34",
          "circle-radius": 6,
          "circle-stroke-width": 3,
          "circle-stroke-color": "white",
        },
      })
      m.addSource("area", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      })
      m.addLayer(
        {
          id: "area-fill",
          type: "fill",
          source: "area",
          paint: {
            "fill-color": "#426b86",
            "fill-opacity": 0.035,
          },
        },
        "place-points"
      )
      m.addLayer({
        id: "area-line",
        type: "line",
        source: "area",
        paint: {
          "line-color": "#426b86",
          "line-width": 2,
          "line-dasharray": [3, 2],
        },
      })
      m.addLayer({
        id: "station-clusters",
        type: "circle",
        source: "stations",
        filter: ["has", "point_count"],
        paint: {
          "circle-color": "#426b86",
          "circle-radius": 16,
          "circle-stroke-color": "white",
          "circle-stroke-width": 2,
        },
      })
      m.addLayer({
        id: "station-count",
        type: "symbol",
        source: "stations",
        filter: ["has", "point_count"],
        layout: {
          "text-field": ["get", "point_count_abbreviated"],
          "text-font": ["Noto Sans Regular"],
          "text-size": 12,
        },
        paint: { "text-color": "white" },
      })
      m.addLayer({
        id: "station-points",
        type: "circle",
        source: "stations",
        filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-color": ["get", "color"],
          "circle-radius": ["case", ["get", "selected"], 12, 8],
          "circle-stroke-width": 2,
          "circle-stroke-color": "white",
        },
      })
      m.addLayer({
        id: "station-labels",
        type: "symbol",
        source: "stations",
        minzoom: 7,
        filter: [
          "all",
          ["!", ["has", "point_count"]],
          ["==", ["get", "labelled"], true],
        ],
        layout: {
          "text-field": [
            "step",
            ["zoom"],
            ["get", "name"],
            10,
            ["get", "label"],
          ],
          "text-font": ["Noto Sans Regular"],
          "text-size": 12,
          "text-offset": [0, 1.6],
          "text-anchor": "top",
        },
        paint: {
          "text-color": "#183a34",
          "text-halo-color": "white",
          "text-halo-width": 3,
        },
      })
      m.addLayer({
        id: "reading-points",
        type: "circle",
        source: "reading-stations",
        paint: {
          "circle-color": ["get", "color"],
          "circle-radius": [
            "case",
            ["get", "source"],
            10,
            ["get", "selected"],
            9,
            6,
          ],
          "circle-stroke-color": "white",
          "circle-stroke-width": 2,
        },
        layout: {
          "circle-sort-key": [
            "case",
            ["get", "source"],
            2,
            ["get", "selected"],
            1,
            0,
          ],
        },
      })
      m.addLayer({
        id: "reading-source-ring",
        type: "circle",
        source: "reading-stations",
        filter: ["==", ["get", "source"], true],
        paint: {
          "circle-radius": 13,
          "circle-opacity": 0,
          "circle-stroke-color": ["get", "color"],
          "circle-stroke-width": 3,
        },
      })
      m.addLayer({
        id: "selected-station-ring",
        type: "circle",
        source: "stations",
        filter: ["==", ["get", "selected"], true],
        paint: {
          "circle-radius": 15,
          "circle-opacity": 0,
          "circle-stroke-color": ["get", "color"],
          "circle-stroke-width": 3,
        },
      })
      for (const layer of [
        "station-points",
        "station-labels",
        "reading-points",
      ]) {
        m.on("mouseenter", layer, (e) => {
          const id = e.features?.[0]?.properties?.id
          if (id) hoverRef.current(id)
        })
        m.on("mouseleave", layer, () => hoverRef.current(null))
        m.on("click", layer, (e) => {
          const id = e.features?.[0]?.properties?.id
          if (id) selectRef.current(id)
        })
      }
      m.on("click", "station-clusters", async (e) => {
        const f = e.features?.[0]
        if (!f || f.geometry.type !== "Point") return
        const zoom = await (
          m.getSource("stations") as GeoJSONSource
        ).getClusterExpansionZoom(f.properties.cluster_id)
        m.easeTo({ center: f.geometry.coordinates as [number, number], zoom })
      })
      for (const id of [
        "station-points",
        "reading-points",
        "station-clusters",
      ]) {
        m.on("mouseenter", id, () => {
          m.getCanvas().style.cursor = "pointer"
        })
        m.on("mouseleave", id, () => {
          m.getCanvas().style.cursor = ""
        })
      }
      setReady(true)
    })
    return () => {
      setReady(false)
      lastFlown.current = null
      m.remove()
      map.current = null
    }
  }, [locale, selectRef, placeRef, viewRef, hoverRef])
  useEffect(() => {
    const instance = map.current
    if (!ready || !instance?.getLayer("station-labels")) return
    const dark = resolvedTheme === "dark"
    const surface = mapSurfaceColors(dark)
    // Restyle the existing map so the camera, pins and selected station survive.
    for (const layer of stationBasemap(locale, dark)) {
      if (!("paint" in layer)) continue
      for (const [property, value] of Object.entries(layer.paint ?? {})) {
        const paintKey = property as Parameters<
          typeof instance.setPaintProperty
        >[1]
        instance.setPaintProperty(layer.id, paintKey, value)
      }
    }
    instance.setPaintProperty("place-labels", "text-color", [
      "get",
      "statusColor",
    ])
    instance.setPaintProperty("place-labels", "text-halo-color", surface.land)
    instance.setPaintProperty("place-points", "circle-color", [
      "get",
      "statusColor",
    ])
    instance.setPaintProperty(
      "location-point",
      "circle-color",
      dark ? surface.label : "#183a34"
    )
    instance.setPaintProperty(
      "station-labels",
      "text-color",
      dark ? "#eceef1" : "#183a34"
    )
    instance.setPaintProperty(
      "station-labels",
      "text-halo-color",
      dark ? surface.land : "#ffffff"
    )
    instance.setPaintProperty(
      "area-line",
      "line-color",
      dark ? "#8bb6d4" : "#426b86"
    )
  }, [ready, locale, resolvedTheme])
  useEffect(() => {
    if (!ready || !map.current?.getSource("stations")) return
    const palette = measurementColors(document.documentElement)
    map.current.setPaintProperty(
      "station-clusters",
      "circle-color",
      palette[topic === "all" ? "mixed" : topic]
    )
    map.current.setPaintProperty(
      "station-count",
      "text-color",
      getComputedStyle(document.documentElement)
        .getPropertyValue("--measurement-contrast")
        .trim()
    )
    const points: GeoJSON.FeatureCollection<GeoJSON.Point> = {
      type: "FeatureCollection",
      features: stations.map((station) => ({
        type: "Feature",
        geometry: {
          type: "Point",
          coordinates: [station.longitude, station.latitude],
        },
        properties: {
          id: station.id,
          selected: station.id === activeId,
          labelled:
            station.id === activeId ||
            station.id === labelId ||
            station.id === sourceId,
          source: station.id === sourceId,
          name: station.name,
          label:
            topic !== "all" && station.readings[topic]
              ? `${station.name} · ${topic === "air" ? t(airClassKeys[station.readings[topic]!.value] ?? "unavailable") : `${number(station.readings[topic]!.value)} ${station.readings[topic]!.unit}`}`
              : station.name,
          color: palette[stationMeasurement(station, topic)],
        },
      })),
    }
    const empty: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: [],
    }
    ;(map.current.getSource("stations") as GeoJSONSource).setData(
      sourceId ? empty : points
    )
    ;(map.current.getSource("reading-stations") as GeoJSONSource).setData(
      sourceId ? points : empty
    )
    ;(map.current.getSource("location") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: city.data
        ? [
            {
              type: "Feature",
              geometry: {
                type: "Point",
                coordinates: [
                  city.data.place.longitude,
                  city.data.place.latitude,
                ],
              },
              properties: {},
            },
          ]
        : [],
    })
    ;(map.current.getSource("area") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: city.data?.boundary
        ? [{ type: "Feature", geometry: city.data.boundary, properties: {} }]
        : [],
    })
  }, [
    ready,
    stations,
    city.data,
    activeId,
    labelId,
    sourceId,
    topic,
    locale,
    number,
    t,
    resolvedTheme,
  ])
  useEffect(() => {
    if (!ready || !map.current) return
    ;(map.current.getSource("places") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: places
        .filter((place) => place.id !== selected)
        .map((place, rank) => ({
          type: "Feature",
          geometry: {
            type: "Point",
            coordinates: [place.longitude, place.latitude],
          },
          properties: {
            id: place.id,
            name: place.name,
            rank,
            statusColor: place.summary
              ? (resolvedTheme === "dark"
                  ? {
                      low: "#fca5a5",
                      high: "#fca5a5",
                      normal: "#86efac",
                      good: "#86efac",
                      moderate: "#fcd34d",
                      poor: "#fca5a5",
                      unknown: "#94a3b8",
                      stale: "#94a3b8",
                      missing: "#94a3b8",
                    }
                  : {
                      low: "#b91c1c",
                      high: "#b91c1c",
                      normal: "#15803d",
                      good: "#15803d",
                      moderate: "#b45309",
                      poor: "#b91c1c",
                      unknown: "#64748b",
                      stale: "#64748b",
                      missing: "#64748b",
                    }
                )[place.summary.kind]
              : mapSurfaceColors(resolvedTheme === "dark").label,
            label:
              place.name +
              (place.summary?.kind === "low"
                ? " ↓"
                : place.summary?.kind === "high"
                  ? " ↑"
                  : place.summary?.kind === "poor"
                    ? " !"
                    : ""),
            statusText: place.summary
              ? t(
                  ("mapStatus" + place.summary.kind) as Parameters<typeof t>[0]
                ) +
                (place.summary.stationName
                  ? " · " + place.summary.stationName
                  : "") +
                (place.summary.observedAt
                  ? " · " +
                    new Date(place.summary.observedAt).toLocaleString(locale)
                  : "")
              : "",
          },
        })),
    })
  }, [ready, places, selected, resolvedTheme, locale, t])
  const lat = focusStation?.latitude ?? city.data?.place.latitude
  const lon = focusStation?.longitude ?? city.data?.place.longitude
  useEffect(() => {
    if (!map.current?.getSource("stations")) return
    if (ready && !selected && !focusStation) {
      if (lastPlace.current)
        map.current?.fitBounds(GERMANY_BOUNDS, { padding: 65, duration: 700 })
      lastFlown.current = null
      lastPlace.current = null
      return
    }
    lastPlace.current = selected
    const destination = [
      selected,
      focusStation?.id,
      lat,
      lon,
      sourceId,
      sourceId && activeId,
    ].join(":")
    if (
      ready &&
      lat !== undefined &&
      lon !== undefined &&
      lastFlown.current !== destination
    ) {
      lastFlown.current = destination
      const bounds = new maplibregl.LngLatBounds([lon, lat], [lon, lat])
      for (const station of stations) {
        if (sourceId && (station.id === sourceId || station.id === activeId))
          bounds.extend([station.longitude, station.latitude])
      }
      const area = city.data?.boundary
      if (
        !focusStation &&
        area &&
        (area.type === "Polygon" || area.type === "MultiPolygon")
      ) {
        const polygons =
          area.type === "Polygon" ? [area.coordinates] : area.coordinates
        for (const polygon of polygons)
          for (const [x, y] of polygon[0]) bounds.extend([x, y])
      }
      const padding = Math.min(
        40,
        Math.floor(map.current.getCanvas().clientHeight / 7),
        Math.floor(map.current.getCanvas().clientWidth / 7)
      )
      map.current?.fitBounds(bounds, {
        padding: {
          top: padding * 2,
          bottom: padding,
          left: padding,
          right: padding,
        },
        maxZoom: 10,
        duration: 1000,
        essential: false,
      })
    }
  }, [
    ready,
    lat,
    lon,
    selected,
    stations,
    sourceId,
    activeId,
    city.data?.boundary,
    focusStation,
  ])
  useEffect(() => {
    if (!container.current) return
    const observer = new ResizeObserver(() => map.current?.resize())
    observer.observe(container.current)
    return () => observer.disconnect()
  }, [])
  return { container, map, mapError }
}
