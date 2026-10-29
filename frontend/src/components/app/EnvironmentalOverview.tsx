import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import { WaterHistory } from "./WaterHistory"
import {
  waterRequest,
  WATER_VIEW_VERSION,
  type Evidence,
  type GaugeOption,
  type ScalarReading,
  type WaterRegion,
} from "@/services/water-api"

function Quality({ evidence }: { evidence?: Evidence | null }) {
  const { t } = useI18n()
  if (!evidence) return null
  return (
    <p className="evidence-quality">
      {t(
        evidence.quality === "provisional"
          ? "qualityProvisional"
          : evidence.quality === "validated"
            ? "qualityValidated"
            : "qualityUnknown"
      )}
      {evidence.revised ? ` · ${t("revisedReading")}` : ""}
    </p>
  )
}

function Scalar({
  reading,
  kind,
}: {
  reading: ScalarReading
  kind: "temperature" | "discharge"
}) {
  const { t, number, time, relative } = useI18n()
  return (
    <section className="topic-reading">
      <h3>{t(kind)}</h3>
      <p className="scalar-number">
        {reading.value === null ? "—" : number(reading.value)}{" "}
        <span>{kind === "temperature" ? "°C" : "m³/s"}</span>
      </p>
      <p>{reading.station?.name}</p>
      <p className="quiet">
        {reading.observedAt
          ? t(reading.status === "stale" ? "lastObservedAt" : "observedAt", {
              time: time(reading.observedAt),
              relative: relative(reading.observedAt),
            })
          : t(
              kind === "temperature" ? "temperatureMissing" : "dischargeMissing"
            )}
      </p>
      <Quality evidence={reading.evidence} />
      {reading.source && (
        <a href={reading.source.url} target="_blank" rel="noreferrer">
          {t("sourceLink")}
        </a>
      )}
    </section>
  )
}

function UpdateNotice({
  region,
  topic,
}: {
  region: WaterRegion
  topic: string
}) {
  const { t } = useI18n()
  return region.notices?.some(
    (n) => n.code === "source.update_failed" && n.params.topic === topic
  ) ? (
    <p className="topic-notice" role="status">
      {t("sourceUpdateFailed")}
    </p>
  ) : null
}

export function EnvironmentalOverview({ region }: { region: WaterRegion }) {
  const { t, number, unit, time, condition, timeZone } = useI18n()
  const [weatherOpen, setWeatherOpen] = useState(false)
  const waterFinding = region.overviewFindings?.find((f) =>
    f.code.startsWith("gauge.")
  )
  const waterChange = region.findings?.find((f) => f.code === "gauge.change")
  const reference =
    waterFinding?.code === "gauge.reference_comparison"
      ? waterFinding.params
      : null
  const referenceName = t(
    reference?.referenceCode === "MNW"
      ? "referenceMNW"
      : reference?.referenceCode === "MHW"
        ? "referenceMHW"
        : "referenceMW"
  )
  const rainFinding = region.overviewFindings?.some(
    (f) => f.code === "weather.precipitation_window"
  )
  const temperatureFinding = region.overviewFindings?.some(
    (f) => f.code === "weather.temperature"
  )
  return (
    <>
      <p className="quiet station-scope">{t("stationScope")}</p>
      <p className="quiet">{t("timeZone", { zone: timeZone })}</p>
      <section className="overview-findings" aria-label={t("overview")}>
        <article className="overview-finding">
          <div className="section-heading">
            <h3>{t("gaugeLevel")}</h3>
            <span
              className={`condition condition-${waterFinding ? region.water.condition : "unknown"}`}
            >
              {condition(region.water)}
            </span>
          </div>
          {waterFinding && region.water.levelCm !== null ? (
            <>
              <strong className="overview-value">
                {unit(region.water.levelCm, "centimeter")}
              </strong>
              {reference?.differenceCm !== undefined && (
                <p>
                  {t(
                    reference.differenceCm < 0
                      ? "referenceBelow"
                      : reference.differenceCm > 0
                        ? "referenceAbove"
                        : "referenceEqual",
                    {
                      value: unit(
                        Math.abs(reference.differenceCm),
                        "centimeter"
                      ),
                      reference: referenceName,
                    }
                  )}
                </p>
              )}
              {waterChange?.params.deltaCm !== undefined && (
                <p>
                  {t(
                    waterChange.params.deltaCm > 0
                      ? "changeUp"
                      : waterChange.params.deltaCm < 0
                        ? "changeDown"
                        : "changeSame",
                    {
                      value: unit(
                        Math.abs(waterChange.params.deltaCm),
                        "centimeter"
                      ),
                      period: unit(
                        waterChange.params.elapsedHours ?? 24,
                        "hour"
                      ),
                    }
                  )}
                </p>
              )}
            </>
          ) : (
            <p>
              {t(
                region.water.status === "stale"
                  ? "staleOverview"
                  : "noMeasurement"
              )}
            </p>
          )}
          <p className="quiet">
            {region.water.station?.name} · {time(region.water.observedAt)}
          </p>
          <UpdateNotice region={region} topic="water" />
        </article>
        <article className="overview-finding">
          <h3>{t("rainfall24")}</h3>
          {rainFinding && region.rainfall.totalMm !== null ? (
            <strong className="overview-value">
              {unit(region.rainfall.totalMm, "millimeter")}
            </strong>
          ) : (
            <p>
              {t(
                region.rainfall.status === "stale"
                  ? "staleOverview"
                  : "noCompleteObservation"
              )}
            </p>
          )}
          <p className="quiet">{region.rainfall.station?.name}</p>
          <p className="quiet">
            {time(region.rainfall.windowStart)} –{" "}
            {time(region.rainfall.windowEnd)}
          </p>
          <Quality evidence={region.rainfall.evidence} />
          <UpdateNotice region={region} topic="rainfall" />
        </article>
        <article className="overview-finding">
          <h3>{t("temperature")}</h3>
          {temperatureFinding && region.temperature.value !== null ? (
            <strong className="overview-value">
              {t("stationValue", {
                value: number(region.temperature.value),
                unit: "°C",
              })}
            </strong>
          ) : (
            <p>
              {t(
                region.temperature.status === "stale"
                  ? "staleOverview"
                  : "temperatureMissing"
              )}
            </p>
          )}
          <p className="quiet">
            {region.temperature.station?.name} ·{" "}
            {time(region.temperature.observedAt)}
          </p>
          <Quality evidence={region.temperature.evidence} />
          <UpdateNotice region={region} topic="temperature" />
        </article>
      </section>
      <WaterTopic region={region} />
      <details
        className="topic-details"
        onToggle={(e) => setWeatherOpen(e.currentTarget.open)}
      >
        <summary>{t("weatherTopic")}</summary>
        <p className="quiet">{t("weatherDetails")}</p>
        <Scalar reading={region.temperature} kind="temperature" />
        <section className="topic-reading">
          <h3>{t("rainfall24")}</h3>
          <p className="scalar-number">
            {region.rainfall.totalMm === null
              ? "—"
              : unit(region.rainfall.totalMm, "millimeter")}
          </p>
          <p>{region.rainfall.station?.name}</p>
          <p className="quiet">
            {t(region.rainfall.status === "stale" ? "lastWindow" : "window", {
              start: time(region.rainfall.windowStart),
              end: time(region.rainfall.windowEnd),
            })}
          </p>
          <Quality evidence={region.rainfall.evidence} />
        </section>
        {weatherOpen && (
          <WaterHistory region={region} metrics={["rainfall", "temperature"]} />
        )}
        <p className="quiet">{t("temperatureExplanation")}</p>
        <p className="quiet">{t("rainExplanation")}</p>
        <p className="quiet">{t("weatherAttribution")}</p>
        <a
          href="https://opendata.dwd.de/climate_environment/CDC/Nutzungsbedingungen_German.pdf"
          target="_blank"
          rel="noreferrer"
        >
          DWD · CC BY 4.0 ↗
        </a>
        {region.rainfall.source && (
          <p>
            <a
              href={region.rainfall.source.url}
              target="_blank"
              rel="noreferrer"
            >
              {t("rainSource")}
            </a>
          </p>
        )}
      </details>
    </>
  )
}

function WaterTopic({ region }: { region: WaterRegion }) {
  const { t, number, unit, time, condition } = useI18n()
  const [open, setOpen] = useState(false)
  const [gaugeId, setGaugeId] = useState("")
  const options = useQuery({
    queryKey: ["water-gauges", region.discoveryRegion.id, WATER_VIEW_VERSION],
    queryFn: ({ signal }) =>
      waterRequest<{ gauges: GaugeOption[] }>(
        `/regions/${region.discoveryRegion.id}/gauges`,
        false,
        undefined,
        signal
      ),
    enabled: open,
    refetchInterval: 60000,
  })
  const gauge = useQuery({
    queryKey: ["water-gauge", gaugeId, WATER_VIEW_VERSION],
    queryFn: ({ signal }) =>
      waterRequest<Pick<WaterRegion, "water" | "discharge">>(
        `/gauges/${gaugeId}`,
        false,
        undefined,
        signal
      ),
    enabled: open && !!gaugeId,
    refetchInterval: 60000,
  })
  const selected = gaugeId ? gauge.data : region
  return (
    <details
      className="topic-details"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary>{t("waterTopic")}</summary>
      <label className="gauge-picker">
        {t("nearbyGauges")}
        <select value={gaugeId} onChange={(e) => setGaugeId(e.target.value)}>
          <option value="">
            {t("defaultGauge")} · {region.water.station?.name ?? t("noGauge")}
          </option>
          {options.data?.gauges
            .filter((g) => g.id !== region.water.station?.id)
            .map((g) => (
              <option key={g.id} value={g.id}>
                {t("nearbyOption", {
                  station: g.name,
                  distance: number(g.distanceKm),
                })}
              </option>
            ))}
        </select>
      </label>
      {(options.isError || (gaugeId && gauge.isError)) && (
        <p role="alert">
          {t("waterLoadError")}{" "}
          <button
            className="text-button"
            onClick={() => {
              void options.refetch()
              if (gaugeId) void gauge.refetch()
            }}
          >
            {t("retry")}
          </button>
        </p>
      )}
      {gaugeId && gauge.isPending ? (
        <p role="status">{t("loadingWater")}</p>
      ) : (
        selected && (
          <>
            <section className="topic-reading">
              <div className="section-heading">
                <h3>{selected.water.station?.name ?? t("noGauge")}</h3>
                <span>{condition(selected.water)}</span>
              </div>
              <p>{selected.water.station?.waterBody}</p>
              <p className="scalar-number">
                {selected.water.levelCm === null
                  ? "—"
                  : unit(selected.water.levelCm, "centimeter")}
              </p>
              <p className="quiet">{time(selected.water.observedAt)}</p>
              <Quality evidence={selected.water.evidence} />
              {selected.water.meanComparison && (
                <p>
                  {t("publishedMean", {
                    value: unit(
                      selected.water.meanComparison.meanCm,
                      "centimeter"
                    ),
                  })}
                </p>
              )}
              {selected.water.references?.some((r) =>
                ["MNW", "MW", "MHW"].includes(r.shortname)
              ) && (
                <p>
                  {t("sourceReferences")}:{" "}
                  {selected.water.references
                    .filter((r) => ["MNW", "MW", "MHW"].includes(r.shortname))
                    .map(
                      (r) =>
                        `${r.shortname} ${number(r.value)} ${r.unit}${r.timespanStart && r.timespanEnd ? ` (${time(r.timespanStart, true)} – ${time(r.timespanEnd, true)})` : ""}`
                    )
                    .join(" · ")}
                </p>
              )}
              {selected.water.source && (
                <a
                  href={selected.water.source.url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {t("gaugeSource")}
                </a>
              )}
            </section>
            <Scalar reading={selected.discharge} kind="discharge" />
            {open && (
              <WaterHistory
                key={gaugeId}
                region={region}
                gaugeId={gaugeId}
                metrics={["water", "discharge"]}
              />
            )}
            <p className="quiet">{t("gaugeExplanation")}</p>
            <p className="quiet">{t("referenceDefinition")}</p>
            {selected.water.tidal && (
              <p className="quiet">{t("tidalExplanation")}</p>
            )}
            <p className="quiet">{t("dischargeExplanation")}</p>
          </>
        )
      )}
    </details>
  )
}
