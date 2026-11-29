import { measurementTheme } from "./measurement-theme"
import { SeasonalRange } from "./SeasonalRange"
import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import { environmentalApi, requireData } from "@/services/environment-api"
import { pollutantKeys, type Pollutant } from "@/services/measurement-topics"
import type { components } from "@/services/generated-schema"
import type { Topic } from "@/services/discovery-api"

const metrics = {
  water: ["water_level", "instant"],
  discharge: ["discharge", "instant"],
  rainfall: ["precipitation", "rolling_24h"],
  temperature: ["temperature", "hourly"],
  air: ["pm25", "hourly"],
} as const

export function ConditionAssessment({
  stationId,
  topic,
  compact = false,
  summaryOnly = false,
  airMetric = "pm25",
  headingLevel = 4,
}: {
  stationId: string
  topic: Topic
  summaryOnly?: boolean
  compact?: boolean
  airMetric?: Pollutant
  headingLevel?: 3 | 4
}) {
  const { t, number, time } = useI18n()
  const [defaultMetric, resolution] = metrics[topic]
  const metric = topic === "air" ? airMetric : defaultMetric
  const Heading = headingLevel === 3 ? "h3" : "h4"
  const query = useQuery({
    queryKey: ["condition-assessment", stationId, metric, resolution],
    queryFn: async ({ signal }) =>
      requireData(
        await environmentalApi.GET("/api/v1/assessments", {
          params: { query: { station: stationId, metric, resolution } },
          signal,
        })
      ),
    staleTime: 30_000,
    refetchInterval: 60_000,
  })
  const assessment = query.data
  const [clock, setClock] = useState(Date.now)
  useEffect(() => {
    if (!assessment || assessment.availability !== "current") return
    const delay = Math.max(
      0,
      Date.parse(assessment.valid_until) - Date.now() + 1
    )
    const timer = setTimeout(() => setClock(Date.now()), delay)
    return () => clearTimeout(timer)
  }, [assessment])
  if (!assessment)
    return compact ? null : (
      <p className="text-sm text-muted-foreground">
        {t(query.isError ? "assessmentError" : "assessmentLoading")}
        {query.isError && (
          <button
            type="button"
            className="ml-2 underline"
            onClick={() => void query.refetch()}
          >
            {t("retry")}
          </button>
        )}
      </p>
    )
  // Do not keep a current-condition headline after its evidence expires, even
  // while a failed background request leaves previous query data available.
  const expired = clock > Date.parse(assessment.valid_until)
  if (assessment.availability !== "current" || expired)
    return (
      <span className="block text-xs text-muted-foreground">
        {t(
          assessment.availability === "stale" || expired
            ? "assessmentStale"
            : "assessmentMissing"
        )}
      </span>
    )
  const {
    seasonal,
    change,
    week_change: weekChange,
    current,
    record,
  } = assessment
  const official =
    assessment.official_condition &&
    t(
      {
        low: "assessmentWaterLow",
        normal: "assessmentWaterNormal",
        high: "assessmentWaterHigh",
      }[assessment.official_condition] as
        | "assessmentWaterLow"
        | "assessmentWaterNormal"
        | "assessmentWaterHigh"
    )
  const heading = seasonal
    ? t(
        {
          below: "assessmentBelow",
          typical: "assessmentTypical",
          above: "assessmentAbove",
        }[seasonal.classification] as
          | "assessmentBelow"
          | "assessmentTypical"
          | "assessmentAbove"
      )
    : (official ?? t("assessmentLimited"))
  const describeChange = (
    finding: components["schemas"]["AssessmentChange"] | null
  ) =>
    finding &&
    t(
      {
        rising: "assessmentRising",
        falling: "assessmentFalling",
        unchanged: "assessmentUnchanged",
      }[finding.direction] as
        | "assessmentRising"
        | "assessmentFalling"
        | "assessmentUnchanged",
      {
        delta:
          finding.delta !== 0 && number(Math.abs(finding.delta)) === number(0)
            ? `<${number(0.1)}`
            : number(Math.abs(finding.delta)),
        unit: current?.unit ?? "",
        hours: number(finding.elapsed_hours),
      }
    )
  const direction = describeChange(change)
  const weekly = describeChange(weekChange)
  const headline =
    !seasonal && !official ? (direction ?? weekly ?? heading) : heading
  const scope = topic === "air" ? `${t(pollutantKeys[airMetric])} · ` : ""
  if (compact)
    return (
      <span className="mt-1 block text-xs leading-relaxed text-muted-foreground">
        {scope}
        {seasonal || official ? heading : (direction ?? heading)}
        {(seasonal || official) && direction && (
          <span className="block">{direction}</span>
        )}
      </span>
    )
  if (summaryOnly)
    return (
      <div
        data-measurement={measurementTheme(
          topic,
          topic === "air" ? airMetric : undefined
        )}
        className="mt-4 border-l-2 border-primary/40 pl-3"
      >
        <Heading className="text-sm leading-relaxed font-medium">
          {scope}
          {headline}
        </Heading>
      </div>
    )
  return (
    <section
      data-measurement={measurementTheme(
        topic,
        topic === "air" ? airMetric : undefined
      )}
      className="my-5 space-y-3 border-l-2 border-primary/40 pl-4"
    >
      <Heading className="text-base font-semibold">
        {scope}
        {headline}
      </Heading>
      {direction && headline !== direction && (
        <p className="text-sm">{direction}</p>
      )}
      {seasonal && official && <p className="text-sm">{official}</p>}
      {weekly && headline !== weekly && (
        <p className="text-sm">
          <span className="font-medium">{t("assessmentWeek")}</span> {weekly}
        </p>
      )}
      {record && (
        <p className="text-sm">
          <strong>
            {t(
              record.kind === "lowest"
                ? "assessmentLowest"
                : "assessmentHighest"
            )}
            .{" "}
          </strong>
          {t("assessmentRecordScope", {
            start: time(record.start),
            end: time(record.end),
          })}
        </p>
      )}
      <details className="detail-disclosure text-xs text-muted-foreground">
        <summary className="min-h-6 cursor-pointer font-medium">
          {t("assessmentBasis")}
        </summary>
        {seasonal ? (
          <>
            {current?.value != null && (
              <SeasonalRange
                comparison={seasonal}
                value={current.value}
                unit={current.unit}
              />
            )}
            <p className="detail-disclosure text-xs text-muted-foreground">
              {t("assessmentBaseline", {
                years: seasonal.years.join(", "),
                samples: number(seasonal.samples),
                month: number(seasonal.month),
              })}
            </p>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">
            {t("assessmentHistoryNeeded", {
              years: number(assessment.reference_years),
            })}
          </p>
        )}
        {!change && !weekChange && (
          <p className="detail-disclosure text-xs text-muted-foreground">
            {t("assessmentNoChange")}
          </p>
        )}
        <p className="mt-2">{t("assessmentMethod")}</p>
        <p className="mt-2">{t("assessmentLocalScope")}</p>
        {current && (
          <p className="mt-2">
            {t("assessmentEvidence", {
              id: number(current.id),
              revision: number(current.revision),
              time: time(current.end_at),
            })}{" "}
            ·{" "}
            {t(
              current.quality === "validated"
                ? "measurementValidated"
                : current.quality === "provisional"
                  ? "measurementProvisional"
                  : "measurementQualityUnknown"
            )}
          </p>
        )}
        {change && (
          <p className="mt-2">
            {t("assessmentChangeTimes", {
              start: time(change.evidence[0].observed_at),
              end: time(change.evidence[1].observed_at),
            })}
          </p>
        )}
        {weekChange && (
          <p className="mt-2">
            {t("assessmentWeekTimes", {
              start: time(weekChange.evidence[0].observed_at),
              end: time(weekChange.evidence[1].observed_at),
            })}
          </p>
        )}
        <p className="mt-2">
          {assessment.interpretation_version} · {time(assessment.evaluated_at)}
        </p>
      </details>
    </section>
  )
}
