import { useEffect, useRef } from "react"
import { Link } from "@tanstack/react-router"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import type { NearbyStation } from "@/services/discovery-api"
import { ReadingValue } from "./CityMeasurements"
import { topicKeys } from "./discovery-topics"
import type { MapTopic } from "./map-data"

export function MapStationPreview({
  station,
  topic,
  pinned,
  placeId,
  view,
  close,
  keep,
  leave,
}: {
  station: NearbyStation
  topic: MapTopic
  pinned: boolean
  placeId: string | null
  view: () => void
  close: () => void
  keep: () => void
  leave: () => void
}) {
  const { t, relative, time } = useI18n()
  const heading = useRef<HTMLHeadingElement>(null)
  const readingTopic =
    topic === "all"
      ? (station.products.find((item) => station.readings[item]) ??
        station.products[0])
      : topic
  const reading = readingTopic && station.readings[readingTopic]
  useEffect(() => {
    if (pinned) heading.current?.focus({ preventScroll: true })
  }, [pinned, station.id])
  return (
    <section
      data-measurement={readingTopic}
      aria-labelledby="station-preview-heading"
      onMouseEnter={keep}
      onMouseLeave={leave}
      onFocus={keep}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) leave()
      }}
      className="relative shrink-0 border-y bg-card px-5 py-4 text-sm md:absolute md:bottom-12 md:left-14 md:w-[min(20rem,calc(50%-4rem))] md:rounded-xl md:border md:p-4 md:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <h2
          id="station-preview-heading"
          ref={heading}
          tabIndex={-1}
          className="leading-snug font-semibold break-words focus-visible:outline-2 focus-visible:outline-ring"
        >
          {station.name}
        </h2>
        <Button
          variant="ghost"
          size="icon"
          className="-mt-2 -mr-2 min-h-11 min-w-11"
          aria-label={t("mapClosePreview")}
          onClick={close}
        >
          ×
        </Button>
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        {[station.source.toUpperCase(), station.river]
          .filter(Boolean)
          .join(" · ")}
      </p>
      {reading && readingTopic ? (
        <>
          <div className="mt-3 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
            <p className="text-xs text-muted-foreground">
              {t(topicKeys[readingTopic])}
            </p>
            <p className="text-lg font-semibold text-primary tabular-nums">
              <ReadingValue topic={readingTopic} reading={reading} />
            </p>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            <time
              dateTime={reading.observedAt}
              title={time(reading.observedAt)}
            >
              {relative(reading.observedAt)}
            </time>
            {reading.status !== "current" && (
              <span className="font-medium text-amber-800 dark:text-amber-300">
                {" "}
                · {t("conditionStale")}
              </span>
            )}
          </p>
        </>
      ) : (
        <p className="mt-3 text-xs text-muted-foreground">{t("unavailable")}</p>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-4">
        <Button variant="secondary" className="min-h-11 text-xs" onClick={view}>
          {t("mapViewStation")}
        </Button>
        {readingTopic && (
          <Link
            to="/trends"
            search={{
              place: placeId ?? "",
              station: station.id,
              topic: readingTopic,
            }}
            className="inline-flex min-h-11 items-center text-xs font-medium text-primary underline"
          >
            {t("trendsView")}
          </Link>
        )}
      </div>
    </section>
  )
}
