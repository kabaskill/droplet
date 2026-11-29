import { useEffect, useMemo, useRef, useState } from "react"
import { useQuery, keepPreviousData } from "@tanstack/react-query"
import { useNavigate, useSearch } from "@tanstack/react-router"
import { useI18n } from "@/i18n/use-i18n"
import {
  cityOverviewQuery,
  discoveryRequest,
  stationQuery,
  type Topic,
} from "@/services/discovery-api"
import { Button } from "@/components/ui/button"
import { GERMANY_BOUNDS } from "./map-style"
import { useDiscoveryMap } from "./use-discovery-map"
import { CityDetails } from "./CityDetails"
import { MapControls } from "./MapControls"
import { MapStationPreview } from "./MapStationPreview"
import { MapStationDetails } from "./MapStationDetails"
import {
  boundsKey,
  matchesTopic,
  inBounds,
  type MapBounds,
  type MapPlaces,
  type MapView,
  type MapStations,
} from "./map-data"
import type { RenderPlaceActions } from "./PlaceActions"

export function DiscoveryMap({
  selected,
  renderActions,
  close,
}: {
  selected: string | null
  renderActions: RenderPlaceActions
  close: () => void
}) {
  const { t, number } = useI18n()
  const navigate = useNavigate()
  const search = useSearch({ strict: false })
  const filterTopic = search.topic ?? "all"
  const cityId = selected?.startsWith("bkg:") ? selected : null
  const city = useQuery({
    ...cityOverviewQuery(cityId ?? ""),
    enabled: !!cityId,
    refetchInterval: 60_000,
  })
  const detail = useQuery({
    ...stationQuery(search.station ?? ""),
    enabled: !!search.station,
    refetchInterval: 60_000,
  })
  const [view, setView] = useState<MapView | null>(null)
  const [area, setArea] = useState<MapBounds | null>(null)
  const autoSearch = useRef(true)
  const viewRef = useRef<(view: MapView) => void>(() => {})
  const placeRef = useRef<(id: string) => void>(() => {})
  const selectRef = useRef<(id: string) => void>(() => {})
  const hoverRef = useRef<(id: string | null) => void>(() => {})
  const leaveTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const [preview, setPreview] = useState<{
    id: string
    pinned: boolean
  } | null>(null)
  const [manual, setManual] = useState<{ place: string; id: string } | null>(
    null
  )
  const [inspection, setInspection] = useState<{
    place: string
    topic: Topic
    nearbyId?: string
  } | null>(null)
  const context = `${cityId}:${filterTopic}`
  const [previousContext, setPreviousContext] = useState(context)
  if (previousContext !== context) {
    setPreviousContext(context)
    setPreview(null)
    setManual(null)
    setInspection(null)
  }
  useEffect(() => {
    autoSearch.current = true
  }, [city.data?.place.id])
  useEffect(() => {
    viewRef.current = (next) => {
      setView(next)
      if (autoSearch.current) {
        setArea(next.bounds)
        autoSearch.current = false
      }
    }
    return () => {
      if (leaveTimer.current) clearTimeout(leaveTimer.current)
    }
  }, [])
  const bbox = view ? boundsKey(view.bounds) : ""
  const areaBbox = area ? boundsKey(area) : ""
  const places = useQuery({
    queryKey: ["map-places", bbox, (view?.zoom ?? 5) >= 9],
    enabled: !!bbox,
    staleTime: 60_000,
    placeholderData: keepPreviousData,
    queryFn: ({ signal }) =>
      discoveryRequest<MapPlaces>(
        `/map/places?bbox=${bbox}&zoom=${view?.zoom ?? 5}`,
        signal
      ),
  })
  const browsing = useQuery({
    queryKey: ["map-stations", areaBbox, filterTopic],
    enabled: !!areaBbox,
    staleTime: 30_000,
    refetchInterval: 60_000,
    queryFn: ({ signal }) =>
      discoveryRequest<MapStations>(
        `/map/stations?bbox=${areaBbox}&topic=${filterTopic}`,
        signal
      ),
  })
  const topic = inspection?.place === cityId ? inspection.topic : undefined
  const group = topic && city.data?.topics[topic]
  const source = city.data?.stations.find(
    (station) => station.id === group?.primaryId
  )
  const sourceTopic = topic && source?.readings[topic] ? topic : undefined
  const candidates = useMemo(() => {
    if (!city.data) return []
    if (sourceTopic && group && source) {
      const river = sourceTopic === "water" || sourceTopic === "discharge"
      return city.data.stations.filter(
        (station) =>
          station.id === source.id ||
          (group.stationIds.includes(station.id) &&
            station.readings[sourceTopic] &&
            (!river || (source.river && station.river === source.river)))
      )
    }
    return city.data.stations
  }, [city.data, sourceTopic, group, source])
  const stations = useMemo(() => {
    if (sourceTopic) return candidates
    const combined = new Map(
      (browsing.data?.stations ?? []).map((station) => [station.id, station])
    )
    for (const station of candidates) combined.set(station.id, station)
    if (detail.data?.station)
      combined.set(detail.data.station.id, detail.data.station)
    return [...combined.values()].filter((station) =>
      matchesTopic(station, filterTopic)
    )
  }, [browsing.data, candidates, detail.data, filterTopic, sourceTopic])
  const visible = useMemo(
    () =>
      stations
        .filter((station) => view && inBounds(station, view.bounds))
        .sort((a, b) => a.name.localeCompare(b.name)),
    [stations, view]
  )
  const previewStation = stations.find((station) => station.id === preview?.id)
  const activeId = preview?.pinned
    ? preview.id
    : sourceTopic
      ? inspection?.nearbyId
      : manual?.place === cityId
        ? manual.id
        : search.station
  const { container, map, mapError, recenter } = useDiscoveryMap({
    selected: cityId,
    city,
    stations,
    activeId,
    sourceId: sourceTopic ? source?.id : undefined,
    selectRef,
    hoverRef,
    places: places.data?.places ?? [],
    placeRef,
    viewRef,
    topic: filterTopic,
    focusStation: search.station ? detail.data?.station : undefined,
  })
  const keepPreview = () => {
    if (leaveTimer.current) clearTimeout(leaveTimer.current)
  }
  const leavePreview = () => {
    keepPreview()
    leaveTimer.current = setTimeout(
      () => setPreview((old) => (old?.pinned ? old : null)),
      300
    )
  }
  const pinPreview = (id: string) => {
    keepPreview()
    setPreview({ id, pinned: true })
    const station = stations.find((item) => item.id === id)
    if (station && map.current && !sourceTopic)
      map.current.easeTo({
        center: [station.longitude, station.latitude],
        zoom: Math.max(9, map.current.getZoom()),
        duration: 600,
        essential: false,
      })
  }
  const closePreview = () => {
    keepPreview()
    setPreview(null)
    map.current?.getCanvas().focus({ preventScroll: true })
  }
  const selectPlace = (id: string) => {
    if (!id) return
    setPreview(null)
    setManual(null)
    void navigate({
      to: "/",
      search: {
        place: id,
        topic: filterTopic === "all" ? undefined : filterTopic,
      },
    })
  }
  const selectDetail = (id?: string) => {
    setPreview(null)
    setInspection(null)
    void navigate({
      to: "/",
      search: { place: cityId ?? "", topic: search.topic, station: id },
      resetScroll: false,
    })
  }
  const selectSidebarStation = (id: string) => {
    if (!cityId) return
    if (sourceTopic)
      setInspection({ place: cityId, topic: sourceTopic, nearbyId: id })
    else {
      setManual({ place: cityId, id })
      pinPreview(id)
    }
  }
  useEffect(() => {
    placeRef.current = selectPlace
    selectRef.current = pinPreview
    hoverRef.current = (id) => {
      if (!id) {
        leavePreview()
        return
      }
      keepPreview()
      setPreview((old) => (old?.pinned ? old : { id, pinned: false }))
    }
  })
  return (
    <div
      className="relative flex h-full min-h-0 flex-col overflow-hidden md:flex-row"
      onKeyDown={(event) => {
        if (event.key === "Escape" && preview) {
          event.stopPropagation()
          closePreview()
        }
      }}
    >
      <div
        className={`relative min-h-0 min-w-0 flex-1 ${cityId || search.station ? "max-md:h-[52%] max-md:min-h-96 max-md:flex-none" : ""}`}
      >
        <div
          ref={container}
          className="h-full w-full"
          aria-label={t("discoveryMap")}
        />
        <MapControls
          topic={filterTopic}
          filter={(next) => {
            setInspection(null)
            setManual(null)
            setPreview(null)
            void navigate({
              to: "/",
              search: {
                place: cityId ?? "",
                topic: next === "all" ? undefined : next,
              },
              replace: true,
              resetScroll: false,
            })
          }}
          places={places.data?.places ?? []}
          selectPlace={selectPlace}
          selectedName={city.data?.place.name}
          recenter={recenter}
          unavailable={places.isError}
          previewOpen={!!previewStation}
          stations={visible}
          preview={pinPreview}
          germany={() =>
            map.current?.fitBounds(GERMANY_BOUNDS, {
              padding: 65,
              duration: 700,
              essential: false,
            })
          }
        >
          <div className="flex flex-col items-start gap-2">
            {view && areaBbox !== bbox && (
              <Button
                className="pointer-events-auto shadow-sm"
                variant="secondary"
                onClick={() => {
                  setInspection(null)
                  setPreview(null)
                  setArea(view.bounds)
                }}
                disabled={browsing.isFetching}
              >
                {t("mapSearchArea")}
              </Button>
            )}
            <p
              role="status"
              className="max-w-72 rounded-lg bg-card px-3 py-2 text-xs text-muted-foreground shadow-sm"
            >
              {browsing.isError
                ? t("mapStationsError")
                : browsing.isFetching
                  ? t("mapStationsLoading")
                  : browsing.data?.truncated
                    ? t("mapStationsLimited", {
                        count: number(browsing.data.limit),
                      })
                    : t("mapStationCount", { count: number(visible.length) })}
              {browsing.isError && (
                <button
                  className="pointer-events-auto ml-2 min-h-8 underline"
                  onClick={() => void browsing.refetch()}
                >
                  {t("retry")}
                </button>
              )}
            </p>
          </div>
        </MapControls>
        {mapError && (
          <p
            role="status"
            className="absolute inset-x-3 bottom-20 bg-amber-100 p-2.5 text-xs text-amber-950 dark:bg-amber-950 dark:text-amber-100"
          >
            {t("basemapError")}
          </p>
        )}
      </div>
      {previewStation && preview && (
        <MapStationPreview
          station={previewStation}
          pinned={preview.pinned}
          topic={filterTopic}
          placeId={cityId}
          view={() => selectDetail(previewStation.id)}
          close={closePreview}
          keep={keepPreview}
          leave={leavePreview}
        />
      )}
      {search.station ? (
        detail.data?.station ? (
          <MapStationDetails
            station={detail.data.station}
            placeId={cityId}
            close={() => selectDetail()}
          />
        ) : (
          <aside className="min-h-0 flex-1 border-l bg-background p-5 md:max-w-96">
            <p role="status">
              {t(detail.isError ? "mapStationError" : "loadingPlaces")}
            </p>
            <Button variant="link" onClick={() => selectDetail()}>
              {t("backToReadings")}
            </Button>
            {detail.isError && (
              <Button variant="link" onClick={() => void detail.refetch()}>
                {t("retry")}
              </Button>
            )}
          </aside>
        )
      ) : (
        <CityDetails
          key={cityId}
          selected={cityId}
          city={city}
          active={city.data?.stations.find(
            (station) =>
              station.id === (manual?.place === cityId ? manual.id : undefined)
          )}
          sourceTopic={sourceTopic}
          source={source}
          candidates={candidates}
          inspect={(next) => {
            if (cityId) {
              setManual(null)
              setPreview(null)
              setInspection({ place: cityId, topic: next })
            }
          }}
          exitInspection={() => setInspection(null)}
          select={selectSidebarStation}
          dismiss={() => setManual(null)}
          close={() => {
            setManual(null)
            setPreview(null)
            close()
          }}
          actions={city.data && renderActions(city.data.place, "overview")}
        />
      )}
    </div>
  )
}
