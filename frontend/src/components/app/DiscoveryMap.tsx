import { GERMANY_BOUNDS } from "./map-style"
import { useDiscoveryMap } from "./use-discovery-map"
import { CityDetails } from "./CityDetails"
import { useEffect, useMemo, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import {
  cityOverviewQuery,
  discoveryRequest,
  type Topic,
} from "@/services/discovery-api"

import { useNavigate, useSearch } from "@tanstack/react-router"
import { MapControls } from "./MapControls"
import {
  boundsKey,
  matchesTopic,
  type MapPlaces,
  type MapView,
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
  const { t } = useI18n()
  const navigate = useNavigate()
  const filterTopic = useSearch({
    strict: false,
    select: (search) => search.topic ?? ("all" as const),
  })
  const [view, setView] = useState<MapView | null>(null)
  const viewRef = useRef<(view: MapView) => void>(() => {})
  const placeRef = useRef<(id: string) => void>(() => {})
  useEffect(() => {
    viewRef.current = setView
  }, [])
  const bbox = view ? boundsKey(view.bounds) : ""
  const places = useQuery({
    queryKey: ["map-places", bbox, (view?.zoom ?? 5) >= 9],
    enabled: !!bbox,
    staleTime: 60_000,
    queryFn: ({ signal }) =>
      discoveryRequest<MapPlaces>(
        `/map/places?bbox=${bbox}&zoom=${view?.zoom ?? 5}`,
        signal
      ),
  })
  const selectPlace = (id: string) => {
    if (id)
      void navigate({
        to: "/",
        search: {
          place: id,
          topic: filterTopic === "all" ? undefined : filterTopic,
        },
      })
  }
  useEffect(() => {
    placeRef.current = selectPlace
  })
  const [manual, setManual] = useState<{ place: string; id: string } | null>(
    null
  )
  const cityId = selected?.startsWith("bkg:") ? selected : null
  const [inspection, setInspection] = useState<{
    place: string
    topic: Topic
    nearbyId?: string
  } | null>(null)
  if (inspection && inspection.place !== cityId) setInspection(null)
  const city = useQuery({
    ...cityOverviewQuery(cityId ?? ""),
    enabled: !!cityId,
    refetchInterval: 60_000,
  })
  const topic = inspection?.place === cityId ? inspection.topic : undefined
  const group = topic && city.data?.topics[topic]
  const source = city.data?.stations.find(
    (station) => station.id === group?.primaryId
  )
  const sourceTopic = topic && source?.readings[topic] ? topic : undefined
  const activeId = sourceTopic
    ? inspection?.nearbyId
    : manual?.place === cityId
      ? manual.id
      : undefined
  const stations = useMemo(() => {
    if (!city.data) return []
    if (sourceTopic && group && source) {
      const riverTopic = sourceTopic === "water" || sourceTopic === "discharge"
      const candidates = new Set(group.stationIds)
      return city.data.stations.filter(
        (station) =>
          station.id === source.id ||
          (candidates.has(station.id) &&
            station.readings[sourceTopic] &&
            (!riverTopic || (source.river && station.river === source.river)))
      )
    }
    const mapIds = new Set(
      Object.values(city.data.topics).flatMap(({ primaryId, stationIds }) =>
        primaryId
          ? [primaryId, ...stationIds.slice(0, 5)]
          : stationIds.slice(0, 3)
      )
    )
    if (activeId) mapIds.add(activeId)
    return city.data.stations.filter(
      (station) => mapIds.has(station.id) && matchesTopic(station, filterTopic)
    )
  }, [city.data, activeId, sourceTopic, group, source, filterTopic])
  const selectRef = useRef<(id: string) => void>(() => {})
  const { container, map, mapError, recenter } = useDiscoveryMap({
    selected: cityId,
    city,
    stations,
    activeId,
    sourceId: sourceTopic ? source?.id : undefined,
    selectRef,
    places: places.data?.places ?? [],
    placeRef,
    viewRef,
  })
  useEffect(() => {
    selectRef.current = (id) => {
      if (!cityId) return
      if (sourceTopic) {
        setInspection({ place: cityId, topic: sourceTopic, nearbyId: id })
        return
      }
      setManual({ place: cityId, id })
      const station = city.data?.stations.find((item) => item.id === id)
      const instance = map.current
      if (station && instance)
        instance.easeTo({
          center: [station.longitude, station.latitude],
          zoom: Math.max(instance.getZoom(), 9),
          duration: 600,
        })
    }
  }, [cityId, city.data, map, sourceTopic])
  return (
    <div className="relative flex h-full min-h-0 flex-col overflow-hidden md:flex-row">
      <div
        className={`relative min-h-0 min-w-0 flex-1 ${cityId ? "max-md:h-[42%] max-md:min-h-72 max-md:flex-none" : ""}`}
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
          germany={() =>
            map.current?.fitBounds(GERMANY_BOUNDS, {
              padding: 65,
              duration: 700,
              essential: false,
            })
          }
        />
        {mapError && (
          <p
            className="absolute inset-x-3 bottom-20 bg-amber-100 p-2.5 text-xs text-amber-950 dark:bg-amber-950 dark:text-amber-100"
            role="status"
          >
            {t("basemapError")}
          </p>
        )}
      </div>
      <CityDetails
        key={cityId}
        selected={cityId}
        city={city}
        active={city.data?.stations.find((station) => station.id === activeId)}
        sourceTopic={sourceTopic}
        source={source}
        candidates={stations}
        inspect={(topic) => {
          if (cityId) {
            setManual(null)
            setInspection({ place: cityId, topic })
          }
        }}
        exitInspection={() => setInspection(null)}
        select={(id) => selectRef.current(id)}
        dismiss={() => setManual(null)}
        close={() => {
          setManual(null)
          close()
        }}
        actions={city.data && renderActions(city.data.place, "overview")}
      />
    </div>
  )
}
