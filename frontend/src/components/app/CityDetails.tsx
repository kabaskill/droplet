import { Button } from "@/components/ui/button"
import { useEffect, useRef } from "react"
import { useI18n } from "@/i18n/use-i18n"
import type { UseQueryResult } from "@tanstack/react-query"
import type { Discovery, NearbyStation } from "@/services/discovery-api"
import { CityMeasurements, SelectedStation } from "./CityMeasurements"

export function CityDetails({
  selected,
  city,
  active,
  select,
  dismiss,
  close,
  save,
  isSaved,
  isDefault,
  makeDefault,
}: {
  selected: string | null
  city: UseQueryResult<Discovery, Error>
  active?: NearbyStation
  select: (id: string) => void
  dismiss: () => void
  close: () => void
  save: () => void
  isSaved: boolean
  isDefault: boolean
  makeDefault: () => void
}) {
  const { t } = useI18n()
  const detailRef = useRef<HTMLElement>(null)
  const activeId = active?.id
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
      className="relative min-h-0 w-full flex-1 overflow-y-auto overscroll-contain border-t border-border bg-background text-sm md:h-full md:w-[clamp(22rem,43vw,32rem)] md:flex-none md:border-t-0 md:border-l"
      aria-label={t("cityOverview")}
    >
      <header className="border-b border-border bg-card px-4 py-3.5 sm:px-5 sm:py-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="mb-1 text-xs font-medium text-muted-foreground">
              {t("cityOverview")}
            </p>
            <h2 className="text-2xl leading-tight font-semibold tracking-tight text-foreground md:text-3xl">
              {place?.name ?? t("loadingPlaces")}
            </h2>
            {admin && (
              <p className="mt-0.5 text-xs text-muted-foreground">{admin}</p>
            )}
          </div>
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
        {place && (
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" onClick={save}>
              {t(isSaved ? "savedPlace" : "savePlace")}
            </Button>
            {isSaved && (
              <Button
                variant="ghost"
                size="sm"
                disabled={isDefault}
                onClick={makeDefault}
              >
                {t(isDefault ? "defaultPlace" : "makeDefault")}
              </Button>
            )}
          </div>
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
            <CityMeasurements
              key={city.data.place.id}
              overview={city.data}
              select={select}
            />
          )
        )}
        {active && (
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
