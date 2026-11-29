import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import {
  placeContext,
  type Location,
  type NearbyStation,
} from "@/services/discovery-api"
import { topicKeys } from "./discovery-topics"
import type { MapTopic } from "./map-data"

export function MapControls({
  topic,
  filter,
  places,
  selectPlace,
  selectedName,
  recenter,
  germany,
  unavailable,
  children,
  previewOpen,
  stations,
  preview,
}: {
  topic: MapTopic
  filter: (topic: MapTopic) => void
  places: Location[]
  selectPlace: (id: string) => void
  selectedName?: string
  recenter: () => void
  germany: () => void
  stations: NearbyStation[]
  preview: (id: string) => void
  children?: ReactNode
  previewOpen: boolean
  unavailable: boolean
}) {
  const { t } = useI18n()
  return (
    <>
      <div className="pointer-events-none absolute inset-x-3 top-3 flex flex-col items-start gap-2">
        <div
          role="group"
          aria-label={t("trendsTopics")}
          className="pointer-events-auto hidden max-w-full flex-wrap gap-0.5 rounded-xl border bg-card p-1 shadow-sm sm:flex"
        >
          {(
            [
              "all",
              "water",
              "discharge",
              "rainfall",
              "temperature",
              "air",
            ] as const
          ).map((item) => (
            <Button
              key={item}
              variant={topic === item ? "secondary" : "ghost"}
              aria-pressed={topic === item}
              className="min-h-10 px-2.5 text-xs [@media(pointer:coarse)]:min-h-11"
              onClick={() => filter(item)}
            >
              {t(
                item === "all"
                  ? "mapAll"
                  : item === "rainfall"
                    ? "mapRain"
                    : item === "temperature"
                      ? "mapTemperature"
                      : item === "air"
                        ? "mapAir"
                        : topicKeys[item]
              )}
            </Button>
          ))}
        </div>
        <label className="pointer-events-auto flex items-center gap-2 rounded-xl border bg-card px-3 py-1 text-xs shadow-sm sm:hidden">
          {t("trendsTopics")}
          <select
            value={topic}
            className="min-h-11 max-w-44 rounded-md bg-card px-2 text-xs"
            onChange={(event) => filter(event.target.value as MapTopic)}
          >
            {(
              [
                "all",
                "water",
                "discharge",
                "rainfall",
                "temperature",
                "air",
              ] as const
            ).map((item) => (
              <option key={item} value={item}>
                {t(item === "all" ? "mapAll" : topicKeys[item])}
              </option>
            ))}
          </select>
        </label>
        <div className="pointer-events-auto flex max-w-full flex-wrap items-center gap-1 rounded-xl border bg-card p-1 shadow-sm">
          <label className="sr-only" htmlFor="map-place">
            {t("mapPlacesInView")}
          </label>
          <select
            id="map-place"
            value=""
            className="min-h-10 max-w-48 rounded-md bg-card px-2 text-xs focus-visible:outline-2 focus-visible:outline-ring [@media(pointer:coarse)]:min-h-11"
            onChange={(event) => selectPlace(event.target.value)}
          >
            <option value="">{t("mapPlacesInView")}</option>
            {places.map((place) => (
              <option key={place.id} value={place.id}>
                {place.name}
                {placeContext(place) ? ` · ${placeContext(place)}` : ""}
              </option>
            ))}
          </select>
          <label className="sr-only" htmlFor="map-station">
            {t("mapStationsInView")}
          </label>
          <select
            id="map-station"
            value=""
            className="min-h-10 max-w-40 rounded-md bg-card px-2 text-xs focus-visible:outline-2 focus-visible:outline-ring [@media(pointer:coarse)]:min-h-11"
            onChange={(event) => {
              if (event.target.value) preview(event.target.value)
            }}
          >
            <option value="">{t("mapStationsInView")}</option>
            {stations.map((station) => (
              <option key={station.id} value={station.id}>
                {station.name}
              </option>
            ))}
          </select>
          {selectedName && (
            <Button
              variant="ghost"
              className="min-h-10 px-2 text-xs [@media(pointer:coarse)]:min-h-11"
              onClick={recenter}
            >
              {t("mapBackToPlace", { place: selectedName })}
            </Button>
          )}
          <Button
            variant="ghost"
            className="min-h-10 px-2 text-xs [@media(pointer:coarse)]:min-h-11"
            onClick={germany}
          >
            {t("mapGermany")}
          </Button>
        </div>
        {unavailable && (
          <p
            role="status"
            className="pointer-events-auto rounded-lg border bg-card px-3 py-2 text-xs"
          >
            {t("mapPlacesError")}
          </p>
        )}
        {children}
      </div>
      <details
        hidden={previewOpen}
        className="absolute right-3 bottom-9 max-w-64 rounded-lg border bg-card text-xs shadow-sm"
      >
        <summary className="min-h-10 cursor-pointer px-3 py-3 font-medium">
          {t("mapLegend")}
        </summary>
        <ul className="space-y-2 px-3 pb-3 text-muted-foreground">
          <li className="flex items-center gap-2">
            <span aria-hidden className="size-2.5 rounded-full bg-[#196b91]" />
            {t("mapRiverStations")}
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden className="size-2.5 rounded-full bg-[#16806d]" />
            {t("mapWeatherStations")}
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden className="size-2.5 rounded-full bg-[#79649e]" />
            {t("airStation")}
          </li>
          <li>{t("mapLegendSelection")}</li>
          <li>{t("mapLegendAge")}</li>
        </ul>
      </details>
    </>
  )
}
