import type { Discovery, Topic } from "@/services/discovery-api"
import { useI18n } from "@/i18n/use-i18n"
import { ReadingValue } from "./CityMeasurements"
import { topicKeys } from "./discovery-topics"

const providers = {
  water: "pegelonline",
  discharge: "pegelonline",
  air: "uba",
  rainfall: "dwd",
  temperature: "dwd",
}
const topics = Object.keys(topicKeys) as Topic[]

function primary(city: Discovery, topic: Topic) {
  return city.stations.find((s) => s.id === city.topics[topic].primaryId)
}

type ReadingChange =
  | "refreshNew"
  | "refreshCorrected"
  | "refreshStation"
  | "refreshAvailable"
  | "refreshOlder"
  | "refreshMissing"

function changeFor(
  topic: Topic,
  previous: Discovery,
  latest: Discovery
): ReadingChange | null {
  const before = primary(previous, topic)
  const after = primary(latest, topic)
  const oldReading = before?.readings[topic]
  const reading = after?.readings[topic]
  if (!reading) return oldReading ? "refreshMissing" : null
  if (!oldReading) return "refreshAvailable"
  if (before?.id !== after?.id || before?.name !== after?.name)
    return "refreshStation"
  const delta =
    Date.parse(reading.observedAt) - Date.parse(oldReading.observedAt)
  if (delta > 0) return "refreshNew"
  if (delta < 0) return "refreshOlder"
  if (reading.value !== oldReading.value || reading.unit !== oldReading.unit)
    return "refreshCorrected"
  return null
}

export function compareReadings(
  previous: Discovery | undefined,
  latest: Discovery
) {
  if (!previous) return null
  return topics.flatMap((topic) => {
    const change = changeFor(topic, previous, latest)
    return change ? [{ topic, change }] : []
  })
}

export function RefreshResult({
  result,
  dismiss,
}: {
  result: { latest: Discovery; changed: ReturnType<typeof compareReadings> }
  dismiss: () => void
}) {
  const { t, time } = useI18n()
  const { latest, changed } = result
  return (
    <section>
      <div className="flex items-start justify-between gap-3">
        <div role="status">
          <p className="font-medium">
            {latest.place.name}
            {!changed?.length &&
              ` · ${t(changed === null ? "refreshLoaded" : "refreshUnchanged")}`}
          </p>
          {!!changed?.length && (
            <ul className="mt-1 space-y-1 text-xs">
              {changed.map(({ topic, change }) => {
                const station = primary(latest, topic)
                const reading = station?.readings[topic]
                return (
                  <li key={topic}>
                    <p>
                      {t(topicKeys[topic])} · {t(change)}
                    </p>
                    {reading && (
                      <p className="text-muted-foreground">
                        {change === "refreshStation" && `${station?.name} · `}
                        <ReadingValue topic={topic} reading={reading} /> ·{" "}
                        <time dateTime={reading.observedAt}>
                          {time(reading.observedAt)}
                        </time>
                      </p>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </div>
        <button
          type="button"
          aria-label={t("refreshDismiss")}
          className="px-2"
          onClick={dismiss}
        >
          ×
        </button>
      </div>
      <details className="text-xs">
        <summary className="cursor-pointer py-1 text-primary">
          {t("refreshTimes")}
        </summary>
        <ul className="divide-y">
          {topics.map((topic) => {
            const station = primary(latest, topic)
            const reading = station?.readings[topic]
            const provider = providers[topic]
            const check = latest.meta?.providerChecks?.[provider]
            const checkLabel = !check
              ? t("providerUnchecked")
              : t(
                  check.status === "running"
                    ? "providerRunning"
                    : check.status === "succeeded"
                      ? "providerFinished"
                      : check.status === "no_data"
                        ? "providerEmpty"
                        : "providerIncomplete",
                  { time: time(check.finishedAt ?? check.startedAt) }
                )
            return (
              <li key={topic} className="py-1.5">
                <p className="font-medium">
                  {t(topicKeys[topic])}
                  {station && ` · ${station.name}`}
                </p>
                <p>
                  {reading
                    ? t("refreshMeasured", { time: time(reading.observedAt) })
                    : t("unavailable")}
                </p>
                <p className="text-muted-foreground">
                  {provider.toUpperCase()} · {checkLabel}
                </p>
              </li>
            )
          })}
        </ul>
      </details>
    </section>
  )
}
