import { useState } from "react"
import { useQuery } from "@tanstack/react-query"

import { useI18n } from "@/i18n/use-i18n"
import type { Topic } from "@/services/discovery-api"
import { environmentalApi, requireData } from "@/services/environment-api"
import type { components } from "@/services/generated-schema"

const measurements = {
  water: ["water_level", "instant"],
  discharge: ["discharge", "instant"],
  rainfall: ["precipitation", "hourly"],
  temperature: ["temperature", "hourly"],
  air: ["pm25", "hourly"],
} as const

const pollutants = {
  pm25: "airPM25",
  pm10: "airPM10",
  no2: "airNO2",
  o3: "airO3",
} as const

const qualityLabels = {
  validated: "measurementValidated",
  provisional: "measurementProvisional",
  unknown: "measurementQualityUnknown",
  withdrawn: "measurementWithdrawn",
} as const

const windowLabels = {
  partial: "measurementCoveragePartial",
  no_data: "measurementNoHistory",
  failed: "measurementImportFailed",
  unavailable: "measurementProviderLimit",
  observed: "measurementCoverageObserved",
} as const

type Observation = components["schemas"]["Observation"]
type TrendBucket = components["schemas"]["TrendBucket"]

function DailyChart({
  buckets,
  days,
  useTotals,
}: {
  buckets: TrendBucket[]
  days: number
  useTotals: boolean
}) {
  const { t, number } = useI18n()
  const values = buckets.flatMap((bucket) =>
    useTotals
      ? bucket.total == null
        ? []
        : [0, bucket.total]
      : [bucket.minimum, bucket.maximum]
  )
  if (values.length === 0) return null
  const minimum = Math.min(...values)
  const maximum = Math.max(...values)
  const spread = maximum - minimum || 1
  const latest = buckets.at(-1)
  if (!latest) return null
  const end = Date.parse(latest.day)
  const byDay = new Map(
    buckets.map((bucket) => [Date.parse(bucket.day), bucket])
  )
  const width = Math.min(days, 31)
  return (
    <figure>
      <figcaption className="mb-1 flex justify-between gap-3">
        <span>{t("measurementChart")}</span>
        <span className="tabular-nums">
          {number(minimum)} – {number(maximum)}
        </span>
      </figcaption>
      <div
        aria-hidden="true"
        className="flex h-16 items-stretch gap-px border-b border-border"
      >
        {Array.from({ length: width }, (_, index) => {
          const day = end - (width - 1 - index) * 86_400_000
          const bucket = byDay.get(day)
          const low = useTotals ? 0 : bucket?.minimum
          const high = useTotals ? bucket?.total : bucket?.maximum
          return (
            <div key={day} className="relative min-w-0 flex-1">
              {low != null && high != null && (
                <span
                  className="absolute inset-x-0 block min-h-0.5 rounded-sm bg-primary"
                  style={{
                    bottom: `${((low - minimum) / spread) * 95}%`,
                    height: `${((high - low) / spread) * 95}%`,
                  }}
                />
              )}
            </div>
          )
        })}
      </div>
    </figure>
  )
}

function formatDatum(datum: unknown, number: (value: number) => string) {
  if (
    datum &&
    typeof datum === "object" &&
    "value" in datum &&
    typeof datum.value === "number" &&
    "unit" in datum &&
    typeof datum.unit === "string"
  ) {
    return `${number(datum.value)} ${datum.unit}`
  }
}

function formatLocation(location: unknown, number: (value: number) => string) {
  if (
    location &&
    typeof location === "object" &&
    "latitude" in location &&
    typeof location.latitude === "number" &&
    "longitude" in location &&
    typeof location.longitude === "number"
  ) {
    return `${number(location.latitude)}°, ${number(location.longitude)}°`
  }
}

function ObservationDetails({ point }: { point: Observation }) {
  const { t, number, time } = useI18n()
  const reference = formatDatum(point.metadata.gaugeZero, number)
  return (
    <dl className="space-y-2">
      <div>
        <dt className="font-semibold">{t("measurementLatest")}</dt>
        <dd>
          {point.value == null
            ? t("measurementWithdrawn")
            : `${number(point.value)} ${point.unit}`}
          {" · "}
          {time(point.end_at)}
        </dd>
        {point.start_at !== point.end_at && (
          <dd>
            {t("measurementStart")} {time(point.start_at)}
          </dd>
        )}
      </div>
      <div>
        <dt className="font-semibold">{t("measurementQuality")}</dt>
        <dd>{t(qualityLabels[point.quality])}</dd>
      </div>
      {reference && (
        <div>
          <dt className="font-semibold">{t("measurementDatum")}</dt>
          <dd>{reference}</dd>
        </div>
      )}
      <details>
        <summary className="cursor-pointer font-semibold">
          {t("measurementProvenance")}
        </summary>
        <p>
          {t("measurementImported")} {time(point.ingested_at)}
        </p>
        <p>
          {t("measurementRevision")} {number(point.revision)}
        </p>
        {Object.keys(point.source_flags).length > 0 && (
          <pre className="mt-2 overflow-auto whitespace-pre-wrap">
            {JSON.stringify(point.source_flags, null, 2)}
          </pre>
        )}
        <a className="underline" href={point.source_url}>
          {t("measurementSourceRecord")}
        </a>
      </details>
    </dl>
  )
}

const historyPeriods = [7, 30, 90, 365] as const

export function MeasurementDetails({
  stationId,
  topic,
  observedAt,
  initiallyOpen = false,
}: {
  stationId: string
  topic: Topic
  initiallyOpen?: boolean
  observedAt?: string
}) {
  const { t, number, time } = useI18n()
  const [open, setOpen] = useState(initiallyOpen)
  const [days, setDays] = useState<number>(() => {
    const age = observedAt
      ? (Date.now() - Date.parse(observedAt)) / 86_400_000
      : 0
    return historyPeriods.find((period) => period > age) ?? 365
  })
  const [pollutant, setPollutant] = useState<keyof typeof pollutants>("pm25")
  const [rainResolution, setRainResolution] = useState<
    "rolling_24h" | "hourly"
  >("rolling_24h")
  const [selectedMetric, defaultResolution] = measurements[topic]
  const resolution = topic === "rainfall" ? rainResolution : defaultResolution
  const hourlyRain = topic === "rainfall" && resolution === "hourly"
  const metric = topic === "air" ? pollutant : selectedMetric

  const history = useQuery({
    queryKey: ["measurement-details", stationId, metric, resolution, days],
    enabled: open,
    staleTime: 60_000,
    queryFn: async ({ signal }) => {
      const end = new Date()
      const start = new Date(end.getTime() - days * 86_400_000)
      const station = stationId
      const range = {
        station,
        metric,
        resolution,
        start: start.toISOString(),
        end: end.toISOString(),
      }
      const [trend, coverage, observations] = await Promise.all([
        environmentalApi.GET("/api/v1/trends", {
          params: { query: range },
          signal,
        }),
        environmentalApi.GET("/api/v1/coverage", {
          params: { query: { station, metric, limit: 10 } },
          signal,
        }),
        environmentalApi.GET("/api/v1/observations", {
          params: { query: { ...range, limit: 1 } },
          signal,
        }),
      ])
      return {
        trend: requireData(trend),
        coverage: requireData(coverage),
        latest: requireData(observations).items[0],
      }
    },
  })

  const sources = useQuery({
    queryKey: ["environmental-sources"],
    enabled: open,
    staleTime: 60_000,
    queryFn: async ({ signal }) =>
      requireData(await environmentalApi.GET("/api/v1/sources", { signal })),
  })
  const source = sources.data?.find((item) =>
    stationId.startsWith(item.id + ":")
  )
  const series = history.data?.coverage.series.find(
    (item) => item.resolution === resolution
  )
  const buckets = history.data?.trend.buckets ?? []
  const datums = new Set(
    buckets.map((bucket) => JSON.stringify(bucket.gauge_zero))
  )
  const showGaugeChange = topic === "water" && datums.size > 1
  const stationConfigurations = new Set(
    buckets.map((bucket) => JSON.stringify(bucket.station_configuration))
  )
  const showStationChange = stationConfigurations.size > 1

  return (
    <details
      className="mt-4 border-t border-border pt-4 text-sm text-foreground"
      open={open}
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="cursor-pointer font-semibold">
        {t("measurementDetails")}
      </summary>
      <div className="mt-4 space-y-4">
        <div className="flex flex-wrap gap-3">
          <label>
            {t("measurementPeriod")}{" "}
            <select
              className="rounded border bg-card p-1"
              value={days}
              onChange={(event) => setDays(Number(event.target.value))}
            >
              {historyPeriods.map((period) => (
                <option value={period} key={period}>
                  {t("measurementDays", { count: period })}
                </option>
              ))}
            </select>
          </label>
          {topic === "rainfall" && (
            <label>
              {t("measurementResolution")}{" "}
              <select
                className="max-w-full rounded border bg-card p-1"
                value={rainResolution}
                onChange={(event) =>
                  setRainResolution(
                    event.target.value as "rolling_24h" | "hourly"
                  )
                }
              >
                <option value="rolling_24h">
                  {t("measurementRollingRain")}
                </option>
                <option value="hourly">{t("measurementHourlyRain")}</option>
              </select>
            </label>
          )}
          {topic === "air" && (
            <label>
              {t("airPollutant")}{" "}
              <select
                className="max-w-full rounded border bg-card p-1"
                value={pollutant}
                onChange={(event) =>
                  setPollutant(event.target.value as keyof typeof pollutants)
                }
              >
                {Object.entries(pollutants).map(([id, key]) => (
                  <option key={id} value={id}>
                    {t(key)}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {topic === "rainfall" && (
          <p>
            {t(
              hourlyRain ? "measurementRainHours" : "measurementRainRollingHelp"
            )}
          </p>
        )}
        {open && history.isPending && <p role="status">{t("loadingPlaces")}</p>}
        {history.isError && (
          <p role="alert">
            {t("airHistoryError")}{" "}
            <button
              className="underline"
              onClick={() => void history.refetch()}
            >
              {t("retry")}
            </button>
          </p>
        )}
        {history.data && (
          <>
            {showGaugeChange && <p>{t("measurementDatumChange")}</p>}
            {!buckets.length && <p>{t("measurementNoHistory")}</p>}
            {showStationChange && <p>{t("measurementStationChange")}</p>}
            {!showGaugeChange && !showStationChange && (
              <DailyChart
                buckets={buckets}
                days={days}
                useTotals={hourlyRain}
              />
            )}
            {buckets.length > 0 && (
              <div className="max-h-64 overflow-auto overscroll-contain">
                <table className="w-full text-left tabular-nums">
                  <caption className="mb-1 text-left">
                    {t("measurementDaily")} · {history.data.trend.unit}
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">UTC</th>
                      <th scope="col">{t("measurementMin")}</th>
                      <th scope="col">{t("measurementMax")}</th>
                      {hourlyRain && (
                        <th scope="col">{t("measurementTotal")}</th>
                      )}
                      <th scope="col">{t("measurementCount")}</th>
                      {showGaugeChange && (
                        <th scope="col">{t("measurementDatum")}</th>
                      )}
                      {showStationChange && (
                        <th scope="col">{t("measurementStationLocation")}</th>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {[...buckets].reverse().map((bucket) => (
                      <tr
                        className="border-t border-border"
                        key={
                          bucket.day +
                          JSON.stringify(bucket.gauge_zero) +
                          JSON.stringify(bucket.station_configuration)
                        }
                      >
                        <td className="py-1">{bucket.day.slice(0, 10)}</td>
                        <td>{number(bucket.minimum)}</td>
                        <td>{number(bucket.maximum)}</td>
                        {hourlyRain && (
                          <td>
                            {bucket.total == null ? "—" : number(bucket.total)}
                          </td>
                        )}
                        <td>{number(bucket.samples)}</td>
                        {showGaugeChange && (
                          <td>
                            {formatDatum(bucket.gauge_zero, number) ??
                              t("unavailable")}
                          </td>
                        )}
                        {showStationChange && (
                          <td>
                            {formatLocation(
                              bucket.station_configuration,
                              number
                            ) ?? t("unavailable")}
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {series && (
              <p>
                {t("measurementCoverage")} {time(series.first_observed)} –{" "}
                {time(series.last_observed)}
              </p>
            )}
            {history.data.coverage.windows.some(
              (window) => window.status !== "observed"
            ) && (
              <details>
                <summary className="cursor-pointer font-semibold">
                  {t("measurementCoverageNotes")}
                </summary>
                <ul className="mt-1 space-y-1">
                  {history.data.coverage.windows
                    .filter((window) => window.status !== "observed")
                    .map((window) => (
                      <li
                        key={window.dataset + window.start_at + window.end_at}
                      >
                        {time(window.start_at)} – {time(window.end_at)} ·{" "}
                        {t(windowLabels[window.status])}
                      </li>
                    ))}
                </ul>
              </details>
            )}
            {history.data.latest && (
              <ObservationDetails point={history.data.latest} />
            )}
          </>
        )}
        {source && (
          <p>
            <a className="font-semibold underline" href={source.url}>
              {source.name}
            </a>
            {" · "}
            <a className="underline" href={source.license_url}>
              {source.license}
            </a>
            <br />
            {source.attribution}
          </p>
        )}
      </div>
    </details>
  )
}
