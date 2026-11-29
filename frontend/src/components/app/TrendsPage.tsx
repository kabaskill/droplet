import { useEffect, useRef } from "react"
import { Link, useNavigate, useSearch } from "@tanstack/react-router"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import {
  cityOverviewQuery,
  placeContext,
  stationQuery,
  type Topic,
} from "@/services/discovery-api"
import type { RenderPlaceActions } from "./PlaceActions"
import { topicKeys, topicExplanationKeys } from "./discovery-topics"
import { ConditionAssessment } from "./ConditionAssessment"
import { MeasurementDetails } from "./MeasurementDetails"
import { ReadingValue } from "./CityMeasurements"
import { pollutantKeys, type Pollutant } from "@/services/measurement-topics"
import { measurementTheme } from "./measurement-theme"
import { AirDetails } from "./AirDetails"

export function TrendsPage({
  placeId,
  renderActions,
}: {
  placeId: string | null
  renderActions: RenderPlaceActions
}) {
  const { t, time } = useI18n()
  const search: { topic?: Topic; station?: string; pollutant?: Pollutant } =
    useSearch({ from: "/trends" })
  const topic = search.topic ?? "water"
  const pollutant = search.pollutant ?? "pm25"
  const navigate = useNavigate()
  const heading = useRef<HTMLHeadingElement>(null)
  const city = useQuery({
    ...cityOverviewQuery(placeId ?? ""),
    enabled: !!placeId,
    refetchInterval: 60_000,
  })
  const requestedStation = useQuery({
    ...stationQuery(search.station ?? ""),
    enabled: !!search.station,
    refetchInterval: 60_000,
  })
  const requested = requestedStation.data?.station
  const overview = city.data
  const group = overview?.topics[topic]
  const candidates =
    overview?.stations.filter(
      (station) =>
        group?.stationIds.includes(station.id) && station.readings[topic]
    ) ?? []
  if (
    requested?.products.includes(topic) &&
    !candidates.some((item) => item.id === requested.id)
  )
    candidates.push(requested)
  // A direct station link must never silently substitute a city's primary.
  const station = search.station
    ? candidates.find((item) => item.id === search.station)
    : (candidates.find((item) => item.id === group?.primaryId) ?? candidates[0])
  const reading = station?.readings[topic]
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [placeId, topic])
  if (!placeId && !search.station)
    return (
      <main className="min-h-0 flex-1 overflow-auto p-6 sm:p-10">
        <h1 className="text-3xl font-semibold">{t("trends")}</h1>
        <p className="mt-3 text-muted-foreground">{t("trendsChoosePlace")}</p>
        <Link
          to="/"
          className="mt-4 inline-flex min-h-9 items-center text-primary underline"
        >
          {t("explore")}
        </Link>
      </main>
    )
  return (
    <main
      data-measurement={measurementTheme(
        topic,
        topic === "air" ? pollutant : undefined
      )}
      className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-5 sm:px-10 sm:py-8"
    >
      <div className="mx-auto w-full max-w-5xl space-y-8">
        <header>
          <Link
            to="/"
            search={{ place: placeId ?? "", topic, station: search.station }}
            className="inline-flex min-h-9 items-center text-sm text-primary underline"
          >
            {t("trendsBackToMap")}
          </Link>

          <div className="flex items-start justify-between gap-3">
            <h1
              ref={heading}
              tabIndex={-1}
              className="mt-4 text-3xl font-semibold tracking-tight focus-visible:outline-2 focus-visible:outline-ring sm:text-4xl"
            >
              {overview?.place.name ?? requested?.name ?? t("loadingPlaces")}
            </h1>
            {overview && renderActions(overview.place, "overview")}
          </div>
          {overview && (
            <p className="mt-2 text-sm text-muted-foreground">
              {placeContext(overview.place)}
            </p>
          )}
        </header>
        {requestedStation.isError && search.station && (
          <p role="status">
            {t("mapStationError")}{" "}
            <button
              className="min-h-9 underline"
              onClick={() => void requestedStation.refetch()}
            >
              {t("retry")}
            </button>
          </p>
        )}
        {placeId && city.isError && (
          <p role="alert">
            {t("citySearchError")}{" "}
            <button
              className="min-h-9 underline"
              onClick={() => void city.refetch()}
            >
              {t("retry")}
            </button>
          </p>
        )}
        <nav
          aria-label={t("trendsTopics")}
          className="flex flex-wrap gap-x-5 gap-y-1 border-b"
        >
          {(Object.keys(topicKeys) as Topic[])
            .filter((item) => !!placeId || requested?.products.includes(item))
            .map((item) => (
              <Link
                key={item}
                data-measurement={measurementTheme(
                  item,
                  item === "air" && topic === "air" ? pollutant : undefined
                )}
                to="/trends"
                search={{
                  place: placeId ?? "",
                  topic: item,
                  station: requested?.products.includes(item)
                    ? search.station
                    : undefined,
                }}
                aria-current={topic === item ? "page" : undefined}
                className={`inline-flex min-h-11 items-center gap-2 border-b-2 px-0.5 py-2 text-sm ${topic === item ? "border-primary font-semibold text-primary" : "border-transparent text-muted-foreground hover:text-foreground"}`}
              >
                <span
                  aria-hidden="true"
                  className="size-2 shrink-0 rounded-full bg-primary"
                />
                {t(topicKeys[item])}
              </Link>
            ))}
        </nav>
        {((placeId && city.isPending) ||
          (search.station && requestedStation.isPending)) && (
          <p>{t("loadingPlaces")}</p>
        )}
        {(overview || requested) && (
          <>
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 className="text-xl font-semibold">{t(topicKeys[topic])}</h2>
                <details className="detail-disclosure mt-2">
                  <summary>{t("aboutMeasurement")}</summary>
                  <p className="mt-2 max-w-xl text-sm text-muted-foreground">
                    {t(topicExplanationKeys[topic])}
                  </p>
                </details>
              </div>
              {topic === "air" && (
                <label className="flex flex-col gap-1 text-sm font-medium">
                  {t("airPollutant")}
                  <select
                    className="min-h-10 rounded-lg border bg-card px-3 py-2"
                    value={pollutant}
                    onChange={(event) =>
                      void navigate({
                        to: "/trends",
                        search: {
                          place: placeId ?? "",
                          topic,
                          station: station?.id,
                          pollutant: event.target
                            .value as keyof typeof pollutantKeys,
                        },
                      })
                    }
                  >
                    {Object.entries(pollutantKeys).map(([id, key]) => (
                      <option key={id} value={id}>
                        {t(key)}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {station && (
                <label className="flex max-w-full flex-col gap-1 text-sm font-medium">
                  {t("trendsStation")}
                  <select
                    value={station.id}
                    onChange={(event) =>
                      void navigate({
                        to: "/trends",
                        search: {
                          place: placeId ?? "",
                          topic,
                          station: event.target.value,
                          pollutant: search.pollutant,
                        },
                      })
                    }
                    className="min-h-10 max-w-full rounded-lg border bg-card px-3 py-2"
                  >
                    {candidates.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
            {station && reading ? (
              <div key={station.id + topic + pollutant}>
                <ConditionAssessment
                  stationId={station.id}
                  topic={topic}
                  airMetric={pollutant}
                  headingLevel={3}
                />
                <section className="my-6 border-y py-5">
                  <h3 className="text-sm font-medium text-muted-foreground">
                    {t(
                      topic === "air"
                        ? "trendsOfficialAir"
                        : "trendsLatestReading"
                    )}
                  </h3>
                  <p className="mt-2 text-3xl font-semibold tabular-nums">
                    <ReadingValue topic={topic} reading={reading} />
                  </p>
                  <p className="mt-2 text-sm font-medium">
                    {station.name}
                    {station.river && ` · ${station.river}`}
                  </p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    <time dateTime={reading.observedAt}>
                      {time(reading.observedAt)}
                    </time>
                    {reading.status !== "current" &&
                      ` · ${t("conditionStale")}`}
                  </p>

                  {topic === "air" && <AirDetails reading={reading} />}
                </section>
                <MeasurementDetails
                  stationId={station.id}
                  topic={topic}
                  observedAt={reading.observedAt}
                  airMetric={topic === "air" ? pollutant : undefined}
                  standalone
                />
              </div>
            ) : (
              <p className="rounded-xl border p-5 text-muted-foreground">
                {t("trendsNoStation")}
              </p>
            )}
          </>
        )}
      </div>
    </main>
  )
}
