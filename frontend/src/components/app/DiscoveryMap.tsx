import { useEffect, useMemo, useRef, useState } from "react"
import * as maplibregl from "maplibre-gl"
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url"
import type { GeoJSONSource } from "maplibre-gl"
import { Protocol } from "pmtiles"
import { layers, namedFlavor } from "@protomaps/basemaps"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import {
  discoveryRequest,
  type Discovery,
  type Topic,
  type NearbyStation,
} from "@/services/discovery-api"
import type { WaterRegion } from "@/services/water-api"
import "maplibre-gl/dist/maplibre-gl.css"

maplibregl.setWorkerUrl(workerUrl)
const protocol = new Protocol()
maplibregl.addProtocol("pmtiles", protocol.tile)
const topicKeys = {
  water: "gaugeLevel",
  discharge: "discharge",
  rainfall: "rainfall24",
  temperature: "temperature",
} as const
let remembered: { center: [number, number]; zoom: number } | null = null

export function DiscoveryMap({
  selected,
  region,
  save,
  isSaved,
  isDefault,
  makeDefault,
  close,
}: {
  selected: string | null
  region?: WaterRegion
  save: () => void
  isSaved: boolean
  isDefault: boolean
  makeDefault: () => void
  close: () => void
}) {
  const { t, locale, number, time } = useI18n()
  const [topic, setTopic] = useState<Topic>("water")
  const [manual, setManual] = useState<{
    place: string | null
    topic: Topic
    id: string
  } | null>(null)
  const [mapError, setMapError] = useState(false)
  const [ready, setReady] = useState(false)
  const popup = useRef<HTMLElement>(null)
  useEffect(() => {
    if (manual?.id) popup.current?.focus()
  }, [manual])
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const cityId = selected?.startsWith("bkg:") ? selected : null
  const city = useQuery({
    queryKey: ["city-discovery", cityId, topic],
    queryFn: ({ signal }) =>
      discoveryRequest<Discovery>(
        `/locations/${encodeURIComponent(cityId!)}?topic=${topic}`,
        signal
      ),
    enabled: !!cityId,
    refetchInterval: 15000,
  })
  const national = useQuery({
    queryKey: ["station-map", topic],
    queryFn: ({ signal }) =>
      discoveryRequest<{ stations: NearbyStation[] }>(
        `/stations?topic=${topic}`,
        signal
      ),
    refetchInterval: 60000,
  })
  const stations = useMemo(
    () =>
      cityId ? (city.data?.stations ?? []) : (national.data?.stations ?? []),
    [cityId, city.data?.stations, national.data?.stations]
  )
  const activeId =
    manual?.place === selected && manual.topic === topic
      ? manual.id
      : city.data?.highlightedId
  const active = stations.find((s) => s.id === activeId)
  const selectRef = useRef((id: string) =>
    setManual({ place: selected, topic, id })
  )
  useEffect(() => {
    selectRef.current = (id) => {
      setManual({ place: selected, topic, id })
      const station = stations.find((s) => s.id === id)
      if (station)
        map.current?.easeTo({
          center: [station.longitude, station.latitude],
          zoom: Math.max(map.current.getZoom(), 9),
          duration: 700,
        })
    }
  }, [stations, selected, topic])
  useEffect(() => {
    if (!container.current) return
    let m: maplibregl.Map
    try {
      m = new maplibregl.Map({
        container: container.current,
        center: remembered?.center ?? [10.4, 51.1],
        zoom: remembered?.zoom ?? 5.4,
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
        minZoom: 3,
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
          layers: layers("basemap", namedFlavor("light"), { lang: locale }),
        },
      })
    } catch {
      // Report initialization failure after the effect has completed.
      queueMicrotask(() => setMapError(true))
      return
    }
    map.current = m
    m.addControl(new maplibregl.NavigationControl(), "bottom-left")
    m.on("error", () => setMapError(true))
    m.on("moveend", () => {
      remembered = { center: m.getCenter().toArray(), zoom: m.getZoom() }
    })
    m.on("load", () => {
      if (!remembered)
        m.fitBounds(
          [
            [5.8, 47.2],
            [15.1, 55.1],
          ],
          { padding: 65, duration: 0 }
        )
      m.addSource("stations", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
        cluster: true,
        clusterRadius: 35,
        clusterMaxZoom: 8,
      })
      m.addSource("area", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      })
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
          "circle-radius": ["case", ["get", "selected"], 10, 7],
          "circle-stroke-width": 2,
          "circle-stroke-color": "white",
        },
      })
      m.addLayer({
        id: "station-labels",
        type: "symbol",
        source: "stations",
        minzoom: 7,
        filter: ["!", ["has", "point_count"]],
        layout: {
          "text-field": ["get", "label"],
          "text-font": ["Noto Sans Regular"],
          "text-size": 11,
          "text-offset": [0, 1.6],
          "text-anchor": "top",
        },
        paint: { "text-halo-color": "white", "text-halo-width": 2 },
      })
      m.on("click", "station-points", (e) => {
        const id = e.features?.[0]?.properties?.id
        if (id) selectRef.current(id)
      })
      m.on("click", "station-clusters", async (e) => {
        const f = e.features?.[0]
        if (!f || f.geometry.type !== "Point") return
        const zoom = await (
          m.getSource("stations") as GeoJSONSource
        ).getClusterExpansionZoom(f.properties.cluster_id)
        m.easeTo({ center: f.geometry.coordinates as [number, number], zoom })
      })
      for (const id of ["station-points", "station-clusters"]) {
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
      m.remove()
      map.current = null
    }
  }, [locale])
  useEffect(() => {
    if (!ready || !map.current) return
    ;(map.current.getSource("stations") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: stations.map((s) => {
        const r = s.readings[topic]
        return {
          type: "Feature",
          geometry: { type: "Point", coordinates: [s.longitude, s.latitude] },
          properties: {
            id: s.id,
            selected: s.id === activeId,
            label: `${s.name} · ${r ? number(r.value) + " " + r.unit : t("unavailable")}`,
            color:
              r?.status !== "current"
                ? "#879496"
                : r.condition === "low"
                  ? "#b87819"
                  : r.condition === "high"
                    ? "#b74449"
                    : "#16806d",
          },
        }
      }),
    })
    ;(map.current.getSource("area") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: city.data?.boundary
        ? [{ type: "Feature", geometry: city.data.boundary, properties: {} }]
        : [],
    })
  }, [ready, stations, topic, city.data, number, t, activeId])
  const lastFlown = useRef<string | null>(null)
  const lat = city.data?.place.latitude ?? region?.water.station?.latitude
  const lon = city.data?.place.longitude ?? region?.water.station?.longitude
  useEffect(() => {
    const destination = `${selected}:${lat}:${lon}`
    if (
      ready &&
      lat !== undefined &&
      lon !== undefined &&
      lastFlown.current !== destination
    ) {
      lastFlown.current = destination
      map.current?.flyTo({
        center: [lon, lat],
        zoom: 10,
        duration: 1000,
        essential: false,
      })
    }
  }, [ready, lat, lon, selected])
  useEffect(() => {
    if (!container.current) return
    const observer = new ResizeObserver(() => map.current?.resize())
    observer.observe(container.current)
    return () => observer.disconnect()
  }, [])
  useEffect(() => {
    const dismiss = (event: KeyboardEvent) => {
      if (event.key === "Escape") setManual({ place: selected, topic, id: "" })
    }
    window.addEventListener("keydown", dismiss)
    return () => window.removeEventListener("keydown", dismiss)
  }, [selected, topic])
  const detail = useQuery({
    queryKey: ["station-detail", activeId],
    queryFn: ({ signal }) =>
      discoveryRequest<{ station: NearbyStation }>(
        `/stations/${encodeURIComponent(activeId!)}`,
        signal
      ),
    enabled: !!activeId,
    refetchInterval: 15000,
  })
  const reading =
    detail.data?.station?.readings[topic] ?? active?.readings[topic]
  return (
    <div className={`discovery-layout ${cityId ? "with-city" : ""}`}>
      <div className="discovery-map-wrap">
        <div
          className="discovery-canvas"
          ref={container}
          aria-label={t("discoveryMap")}
        />
        <div className="discovery-tools">
          <label>
            {t("mapTopic")}{" "}
            <select
              value={topic}
              onChange={(e) => setTopic(e.target.value as Topic)}
            >
              {Object.entries(topicKeys).map(([id, key]) => (
                <option key={id} value={id}>
                  {t(key)}
                </option>
              ))}
            </select>
          </label>
          <button
            onClick={() =>
              map.current?.fitBounds(
                [
                  [5.8, 47.2],
                  [15.1, 55.1],
                ],
                { padding: 65, duration: 700 }
              )
            }
          >
            {t("fitGermany")}
          </button>
        </div>
        <div className="discovery-legend">
          {t("stationSummary", {
            current: number(
              stations.filter((s) => s.readings[topic]?.status === "current")
                .length
            ),
            total: number(stations.length),
          })}{" "}
          {t("stationLegend")}
        </div>
        {mapError && (
          <p className="map-load-notice" role="status">
            {t("basemapError")}
          </p>
        )}
        {active && (
          <section
            className="station-popover"
            ref={popup}
            tabIndex={-1}
            aria-label={t("stationDetails")}
            onKeyDown={(e) => {
              if (e.key === "Escape")
                setManual({ place: selected, topic, id: "" })
            }}
          >
            <button
              className="popover-close"
              aria-label={t("closeDetails")}
              onClick={() => setManual({ place: selected, topic, id: "" })}
            >
              ×
            </button>
            <h3>{active.name}</h3>
            <p>{t("nearbyScope")}</p>
            {active.distanceKm != null && (
              <p>
                {number(active.distanceKm)} km ·{" "}
                {t(
                  active.inArea
                    ? "insideArea"
                    : active.inArea === false
                      ? "outsideArea"
                      : "boundaryUnknown"
                )}
              </p>
            )}
            <p>
              {active.river ?? "DWD"} · {t(topicKeys[topic])}
            </p>
            <strong>
              {reading
                ? `${number(reading.value)} ${reading.unit}`
                : t("noMeasurement")}
            </strong>
            {reading?.status === "current" && topic === "water" && (
              <p>
                {t(
                  reading.condition === "low"
                    ? "conditionLow"
                    : reading.condition === "high"
                      ? "conditionHigh"
                      : reading.condition === "normal"
                        ? "conditionNormal"
                        : "conditionUnknown"
                )}
              </p>
            )}
            {reading && (
              <>
                <p>
                  {time(reading.observedAt)} ·{" "}
                  {t(
                    reading.status === "current"
                      ? "currentReading"
                      : "conditionStale"
                  )}
                </p>
                {reading.windowStart && (
                  <p>
                    {time(reading.windowStart)} – {time(reading.observedAt)}
                  </p>
                )}
                <p>
                  {t(
                    reading.evidence.quality === "provisional"
                      ? "qualityProvisional"
                      : "qualityUnknown"
                  )}
                </p>
                <a href={reading.sourceUrl} target="_blank" rel="noreferrer">
                  {t("sourceLink")}
                </a>
              </>
            )}
          </section>
        )}
      </div>
      {cityId ? (
        <aside className="city-detail" aria-label={t("nearbyObservations")}>
          <button
            className="detail-close"
            aria-label={t("closeDetails")}
            onClick={close}
          >
            ×
          </button>
          {city.isPending ? (
            <p role="status">{t("loadingPlaces")}</p>
          ) : city.isError ? (
            <p role="alert">
              {t("citySearchError")}{" "}
              <button onClick={() => void city.refetch()}>{t("retry")}</button>
            </p>
          ) : (
            city.data && (
              <>
                <h2>{city.data.place.name}</h2>
                <p>
                  {city.data.place.municipality} · {city.data.place.district} ·{" "}
                  {city.data.place.state}
                </p>
                <button className="save-button" onClick={save}>
                  {t(isSaved ? "savedPlace" : "savePlace")}
                </button>
                {isSaved && (
                  <button
                    className="text-button"
                    disabled={isDefault}
                    onClick={makeDefault}
                  >
                    {t(isDefault ? "defaultPlace" : "makeDefault")}
                  </button>
                )}
                <p>{t("nearbyScope")}</p>
                <p>
                  {t("searchRadius", { distance: number(city.data.radiusKm) })}
                </p>
                {!city.data.highlightedId && (
                  <p role="status">{t("noCurrentNearby")}</p>
                )}
                <p className="quiet">{t("weatherLoadingPolicy")}</p>
                <StationList
                  stations={stations}
                  topic={topic}
                  activeId={activeId}
                  select={(id) => selectRef.current(id)}
                />
                <p className="quiet">{t("boundaryMeaning")}</p>
              </>
            )
          )}
          <Attribution />
        </aside>
      ) : (
        <details className="map-station-list">
          <summary>{t("stationList")}</summary>
          {national.isError ? (
            <p role="alert">{t("citySearchError")}</p>
          ) : (
            <StationList
              stations={stations}
              topic={topic}
              activeId={activeId}
              select={(id) => selectRef.current(id)}
            />
          )}
          <Attribution />
        </details>
      )}
    </div>
  )
}
function StationList({
  stations,
  topic,
  activeId,
  select,
}: {
  stations: NearbyStation[]
  topic: Topic
  activeId?: string | null
  select: (id: string) => void
}) {
  const { t, number, time } = useI18n()
  return (
    <div className="nearby-stations">
      {stations.length === 0 ? (
        <p>{t("noNearby")}</p>
      ) : (
        stations.map((s) => {
          const r = s.readings[topic]
          return (
            <button
              key={s.id}
              className="nearby-station"
              aria-pressed={s.id === activeId}
              onClick={() => select(s.id)}
            >
              <strong>{s.name}</strong>
              <span>
                {s.river ?? "DWD"} ·{" "}
                {s.products.map((p) => t(topicKeys[p])).join(" / ")}
              </span>
              {s.distanceKm !== null && (
                <span>
                  {number(s.distanceKm)} km ·{" "}
                  {t(
                    s.inArea
                      ? "insideArea"
                      : s.inArea === false
                        ? "outsideArea"
                        : "boundaryUnknown"
                  )}
                </span>
              )}
              <span>
                {r
                  ? `${number(r.value)} ${r.unit} · ${time(r.observedAt)} · ${t(r.status === "current" ? "currentReading" : "conditionStale")}`
                  : t("noMeasurement")}
              </span>
              {s.source === "pegelonline" && s.distanceKm !== null && (
                <span>
                  {t(
                    s.hydrology === "river_in_area"
                      ? "riverInArea"
                      : "hydrologyUnknown"
                  )}
                </span>
              )}
            </button>
          )
        })
      )}
    </div>
  )
}
function Attribution() {
  return (
    <p className="geography-attribution">
      © <a href="https://www.bkg.bund.de">BKG</a> 2026 ·{" "}
      <a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a> · GN250 /
      VG250 ·{" "}
      <a href="https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_gn250.pdf">
        Datenquellen
      </a>
    </p>
  )
}
