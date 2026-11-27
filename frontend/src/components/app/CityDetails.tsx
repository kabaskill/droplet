import { Button } from "@/components/ui/button"
import { useEffect, useRef, type ReactNode } from "react"
import { useI18n } from "@/i18n/use-i18n"
import type { UseQueryResult } from "@tanstack/react-query"
import type { Discovery, NearbyStation, Topic } from "@/services/discovery-api"
import {
  CityMeasurements,
  SelectedStation,
  ReadingSource,
} from "./CityMeasurements"

export function CityDetails({
  selected,
  city,
  active,
  select,
  sourceTopic,
  source,
  candidates,
  inspect,
  exitInspection,
  dismiss,
  close,
  actions,
}: {
  selected: string | null
  city: UseQueryResult<Discovery, Error>
  active?: NearbyStation
  select: (id: string) => void
  sourceTopic?: Topic
  source?: NearbyStation
  candidates: NearbyStation[]
  inspect: (topic: Topic) => void
  exitInspection: () => void
  dismiss: () => void
  close: () => void
  actions: ReactNode
}) {
  const { t } = useI18n()
  const detailRef = useRef<HTMLElement>(null)
  const trigger = useRef<HTMLElement | null>(null)
  const activeId = sourceTopic ? undefined : active?.id
  useEffect(() => {
    if (activeId) {
      detailRef.current?.focus({ preventScroll: true })
      detailRef.current?.scrollIntoView({ block: "nearest" })
    }
  }, [activeId])
  if (!selected) return null
  const place = city.data?.place
  const admin = place
    ? [...new Set([place.municipality, place.district, place.state])]
        .filter((value) => value && value !== place.name)
        .join(" · ")
    : ""

  return (
    <aside
      className="relative min-h-0 w-full flex-1 overflow-y-auto overscroll-contain border-t border-border bg-background text-sm md:h-full md:w-[min(50%,32rem)] md:flex-none md:border-t-0 md:border-l"
      aria-label={t("cityOverview")}
    >
      <header className="border-b border-border bg-card px-4 py-3.5 sm:px-5 sm:py-4">
        <div className="flex items-start justify-between gap-3">
          <p className="text-xs font-medium text-muted-foreground">
            {t("cityOverview")}
          </p>
          <Button
            variant="ghost"
            size="icon"
            className="size-7 shrink-0"
            aria-label={t("closeDetails")}
            onClick={close}
          >
            ×
          </Button>
        </div>
        <div className="flex items-center justify-between gap-2">
          <h2 className="min-w-0 flex-1 text-2xl leading-tight font-semibold tracking-tight break-words text-foreground md:text-3xl">
            {place?.name ?? t("loadingPlaces")}
          </h2>
          {actions}
        </div>
        {admin && (
          <p className="mt-0.5 text-xs text-muted-foreground">{admin}</p>
        )}
      </header>
      <div className="space-y-4 p-4 sm:p-5">
        {city.isPending ? (
          <p role="status">{t("loadingPlaces")}</p>
        ) : city.isError && !city.data ? (
          <p role="alert">
            {t("citySearchError")}{" "}
            <Button variant="link" onClick={() => void city.refetch()}>
              {t("retry")}
            </Button>
          </p>
        ) : (
          city.data && (
            <div hidden={!!sourceTopic}>
              <CityMeasurements
                key={city.data.place.id}
                overview={city.data}
                select={select}
                inspect={(topic, button) => {
                  trigger.current = button
                  inspect(topic)
                }}
              />
            </div>
          )
        )}
        {sourceTopic && source && (
          <ReadingSource
            topic={sourceTopic}
            source={source}
            candidates={candidates}
            selectedId={active?.id}
            select={select}
            close={() => {
              exitInspection()
              requestAnimationFrame(() => trigger.current?.focus())
            }}
          />
        )}
        {!sourceTopic && active && (
          <section
            ref={detailRef}
            tabIndex={-1}
            aria-label={t("stationDetails")}
            className="rounded-xl border border-border bg-card p-4 outline-offset-2"
            onKeyDown={(event) => {
              if (event.key === "Escape") dismiss()
            }}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs text-muted-foreground">
                  {t("stationDetails")}
                </p>
                <h3 className="my-1 font-semibold text-foreground">
                  {active.name}
                </h3>
              </div>
              <Button
                variant="ghost"
                size="icon"
                className="size-6 shrink-0"
                aria-label={t("closeStationDetails")}
                onClick={dismiss}
              >
                ×
              </Button>
            </div>
            <SelectedStation key={active.id} station={active} />
          </section>
        )}
      </div>
    </aside>
  )
}
