import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import { topicKeys } from "./discovery-topics"
import type { MapTopic } from "./map-data"

export function MapControls({
  topic,
  filter,
  unavailable,
  children,
  previewOpen,
}: {
  topic: MapTopic
  filter: (topic: MapTopic) => void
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
              data-measurement={item === "all" ? undefined : item}
              variant="ghost"
              aria-pressed={topic === item}
              className={`min-h-10 gap-2 px-2.5 text-xs [@media(pointer:coarse)]:min-h-11 ${topic === item ? "bg-primary/10 font-semibold text-primary" : ""}`}
              onClick={() => filter(item)}
            >
              {item !== "all" && (
                <span
                  aria-hidden="true"
                  className="size-2 shrink-0 rounded-full bg-primary"
                />
              )}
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
        <label
          data-measurement={topic === "all" ? undefined : topic}
          className="pointer-events-auto flex items-center gap-2 rounded-xl border bg-card px-3 py-1 text-xs shadow-sm sm:hidden"
        >
          {t("trendsTopics")}
          <select
            value={topic}
            className="min-h-11 max-w-44 rounded-md bg-card px-2 text-xs text-primary"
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
          {(Object.keys(topicKeys) as Exclude<MapTopic, "all">[]).map(
            (item) => (
              <li
                key={item}
                data-measurement={item}
                className="flex items-center gap-2"
              >
                <span
                  aria-hidden="true"
                  className="size-2.5 shrink-0 rounded-full bg-primary"
                />
                {t(topicKeys[item])}
              </li>
            )
          )}
          <li data-measurement="mixed" className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="size-2.5 shrink-0 rounded-full bg-primary"
            />
            {t("mapMultipleMeasurements")}
          </li>
          <li>{t("mapCityStatusHelp")}</li>
          <li>{t("mapLegendSelection")}</li>
          <li>{t("mapLegendAge")}</li>
        </ul>
      </details>
    </>
  )
}
