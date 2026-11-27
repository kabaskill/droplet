import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import { environmentalApi, requireData } from "@/services/environment-api"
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
}: {
  stationId: string
  topic: Topic
  compact?: boolean
}) {
  const { t, number, time } = useI18n()
  const [metric, resolution] = metrics[topic]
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
  const { seasonal, change, current, record } = assessment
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
  const heading = record
    ? t(record.kind === "lowest" ? "assessmentLowest" : "assessmentHighest")
    : seasonal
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
  const direction =
    change &&
    t(
      {
        rising: "assessmentRising",
        falling: "assessmentFalling",
        unchanged: "assessmentUnchanged",
      }[change.direction] as
        | "assessmentRising"
        | "assessmentFalling"
        | "assessmentUnchanged",
      {
        delta:
          change.delta !== 0 && number(Math.abs(change.delta)) === number(0)
            ? `<${number(0.1)}`
            : number(Math.abs(change.delta)),
        unit: current?.unit ?? "",
        hours: number(change.elapsed_hours),
      }
    )
  const headline =
    !seasonal && !record && !official && direction ? direction : heading
  const scope = topic === "air" ? `${t("airPM25")} · ` : ""
  if (compact)
    return (
      <span className="mt-1 block text-xs leading-relaxed text-muted-foreground">
        {scope}
        {seasonal || record || official ? heading : (direction ?? heading)}
        {(seasonal || record || official) && direction && (
          <span className="block">{direction}</span>
        )}
      </span>
    )
  return (
    <section className="my-4 space-y-2 rounded-xl border bg-card p-4">
      <h4 className="text-base font-semibold">
        {scope}
        {headline}
      </h4>
      {direction && headline !== direction && (
        <p className="text-sm">{direction}</p>
      )}
      {record && (
        <p className="text-sm">
          {t("assessmentRecordScope", {
            start: time(record.start),
            end: time(record.end),
          })}
        </p>
      )}
      {seasonal ? (
        <>
          <p className="text-sm">
            {t("assessmentRange", {
              low: number(seasonal.lower),
              high: number(seasonal.upper),
              median: number(seasonal.median),
              unit: current?.unit ?? "",
            })}
          </p>
          <p className="text-xs text-muted-foreground">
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
      {!change && (
        <p className="text-xs text-muted-foreground">
          {t("assessmentNoChange")}
        </p>
      )}
      <details className="text-xs text-muted-foreground">
        <summary className="min-h-6 cursor-pointer font-medium">
          {t("assessmentBasis")}
        </summary>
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
        <p className="mt-2">
          {assessment.interpretation_version} · {time(assessment.evaluated_at)}
        </p>
      </details>
    </section>
  )
}
