import { GERMANY_BOUNDS } from "./map-style"
import { useDiscoveryMap } from "./use-discovery-map"
import { CityDetails } from "./CityDetails"
import { useEffect, useMemo, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import { discoveryRequest, type Discovery } from "@/services/discovery-api"

export function DiscoveryMap({
  selected,
  save,
  isSaved,
  isDefault,
  makeDefault,
  close,
}: {
  selected: string | null
  save: () => void
  isSaved: boolean
  isDefault: boolean
  makeDefault: () => void
  close: () => void
}) {
  const { t } = useI18n()
  const [manual, setManual] = useState<{ place: string; id: string } | null>(
    null
  )
  const cityId = selected?.startsWith("bkg:") ? selected : null
  const city = useQuery({
    queryKey: ["city-discovery", cityId, "overview"],
    queryFn: ({ signal }) =>
      discoveryRequest<Discovery>(
        `/locations/${encodeURIComponent(cityId!)}?topic=all`,
        signal
      ),
    enabled: !!cityId,
    refetchInterval: 60_000,
  })
  const activeId = manual?.place === cityId ? manual.id : undefined
  const stations = useMemo(() => {
    if (!city.data) return []
    const mapIds = new Set(
      Object.values(city.data.topics).flatMap(({ primaryId, stationIds }) =>
        primaryId
          ? [primaryId, ...stationIds.slice(0, 5)]
          : stationIds.slice(0, 3)
      )
    )
    if (activeId) mapIds.add(activeId)
    return city.data.stations.filter((station) => mapIds.has(station.id))
  }, [city.data, activeId])
  const selectRef = useRef<(id: string) => void>(() => {})
  const { container, map, mapError } = useDiscoveryMap({
    selected: cityId,
    city,
    stations,
    activeId,
    selectRef,
  })
  useEffect(() => {
    selectRef.current = (id) => {
      if (!cityId) return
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
  }, [cityId, city.data, map])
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
              {t("mapStationHint")}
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
        select={(id) => selectRef.current(id)}
        dismiss={() => setManual(null)}
        close={() => {
          setManual(null)
          close()
        }}
        save={save}
        isSaved={isSaved}
        isDefault={isDefault}
        makeDefault={makeDefault}
      />
    </div>
  )
}
