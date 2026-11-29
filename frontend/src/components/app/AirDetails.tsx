import { useI18n } from "@/i18n/use-i18n"
import type { Reading } from "@/services/discovery-api"

const pollutantKeys = {
  "PM2.5": "airPM25",
  PM10: "airPM10",
  NO2: "airNO2",
  O3: "airO3",
} as const

export function AirDetails({ reading }: { reading?: Reading }) {
  const { t, number, time } = useI18n()
  return (
    <div className="mt-3 space-y-3 text-xs text-muted-foreground">
      {reading && (
        <p>
          {t("airProvisional")}
          {reading?.incomplete ? ` · ${t("airPartial")}` : ""}
        </p>
      )}
      <details>
        <summary className="cursor-pointer font-medium">
          {t("airPollutants")}
        </summary>
        <p className="my-2 text-[11px]">{t("airHourlyMean")}</p>
        <dl className="space-y-3">
          {Object.entries(pollutantKeys).map(([id, key]) => {
            const point = reading?.pollutants?.[id]
            return (
              <div
                key={id}
                data-measurement={id.toLowerCase().replace(".", "")}
              >
                <div className="flex justify-between gap-2">
                  <dt className="flex items-center gap-2 text-primary">
                    <span
                      aria-hidden="true"
                      className="size-2 rounded-full bg-primary"
                    />
                    {t(key)}
                  </dt>
                  <dd className="font-semibold tabular-nums">
                    {point ? `${number(point.value)} µg/m³` : t("unavailable")}
                  </dd>
                </div>
                {point && (
                  <p className="mt-1 text-[10px]">
                    {time(point.observedAt)} ·{" "}
                    {t(
                      point.status === "current"
                        ? "currentShort"
                        : "conditionStale"
                    )}
                  </p>
                )}
              </div>
            )
          })}
        </dl>
      </details>
    </div>
  )
}
