import { GERMANY_BOUNDS } from "./map-style"
import { useDiscoveryMap } from "./use-discovery-map"
import { CityDetails } from "./CityDetails"
import { useEffect, useMemo, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import { cityOverviewQuery, type Topic } from "@/services/discovery-api"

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
    return city.data.stations.filter((station) => mapIds.has(station.id))
  }, [city.data, activeId, sourceTopic, group, source])
  const selectRef = useRef<(id: string) => void>(() => {})
  const { container, map, mapError } = useDiscoveryMap({
    selected: cityId,
    city,
    stations,
    activeId,
    sourceId: sourceTopic ? source?.id : undefined,
    selectRef,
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
        className={`relative min-h-0 min-w-0 flex-1 ${cityId ? "max-md:h-[30%] max-md:flex-none" : ""}`}
      >
        <div
          ref={container}
          className="h-full w-full"
          aria-label={t("discoveryMap")}
        />
        <div className="absolute inset-x-3 top-3 flex items-start justify-between gap-2">
          {cityId && (
            <p className="rounded-md border border-border bg-card px-2.5 py-2 text-xs text-foreground">
              {sourceTopic && source
                ? t("mapReadingSource", { station: source.name })
                : t("mapStationHint")}
            </p>
          )}
          <button
            className="ml-auto rounded-md border border-border bg-card p-2 text-xs"
            onClick={() =>
              map.current?.fitBounds(GERMANY_BOUNDS, {
                padding: 65,
                duration: 700,
              })
            }
          >
            {t("fitGermany")}
          </button>
        </div>
        {mapError && (
          <p
            className="absolute inset-x-3 top-14 bg-amber-100 p-2.5 text-xs text-amber-950 dark:bg-amber-950 dark:text-amber-100"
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
