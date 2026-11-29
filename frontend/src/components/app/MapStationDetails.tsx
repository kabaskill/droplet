import { useEffect, useRef } from "react"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import type { NearbyStation } from "@/services/discovery-api"
import { SelectedStation } from "./CityMeasurements"

export function MapStationDetails({
  station,
  placeId,
  close,
}: {
  station: NearbyStation
  placeId: string | null
  close: () => void
}) {
  const { t } = useI18n()
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [station.id])
  return (
    <aside
      aria-label={t("stationDetails")}
      onKeyDown={(event) => {
        if (event.key === "Escape") close()
      }}
      className="min-h-0 w-full flex-1 overflow-y-auto border-t bg-background px-5 py-5 text-sm sm:px-6 md:h-full md:w-[min(50%,32rem)] md:flex-none md:border-t-0 md:border-l"
    >
      <div className="flex items-start justify-between gap-3 border-b pb-5">
        <h2
          ref={heading}
          tabIndex={-1}
          className="text-2xl font-semibold tracking-tight break-words focus-visible:outline-2 focus-visible:outline-ring"
        >
          {station.name}
        </h2>
        <Button
          variant="ghost"
          size="icon"
          className="shrink-0"
          aria-label={t("closeDetails")}
          onClick={close}
        >
          ×
        </Button>
      </div>
      <div className="pt-5">
        <SelectedStation station={station} placeId={placeId ?? ""} />
      </div>
    </aside>
  )
}
