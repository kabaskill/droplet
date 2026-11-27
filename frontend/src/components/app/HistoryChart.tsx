import { useI18n } from "@/i18n/use-i18n"
import type { components } from "@/services/generated-schema"
import { chartDays } from "./history-chart"

export function HistoryChart({
  buckets,
  start,
  end,
  totals,
  unit,
}: {
  buckets: components["schemas"]["TrendBucket"][]
  start: string
  end: string
  totals: boolean
  unit: string
}) {
  const { t, number } = useI18n()
  const days = chartDays(buckets, start, end, totals)
  const values = days.flatMap((day) =>
    day.low == null || day.high == null ? [] : [day.low, day.high]
  )
  if (!values.length) return null
  const minimum = Math.min(...values)
  const maximum = Math.max(...values)
  const spread = maximum - minimum || 1
  const y = (value: number) => 168 - ((value - minimum) / spread) * 156
  const gapCount = days.filter((day) => day.high == null).length
  return (
    <figure className="space-y-3">
      <figcaption className="text-sm font-medium">
        {t(totals ? "trendsDailyTotals" : "trendsDailyRange")} · {unit}
      </figcaption>
      <div className="flex gap-3" aria-hidden="true">
        <div className="flex shrink-0 flex-col justify-between py-2 text-xs text-muted-foreground tabular-nums">
          <span>{number(maximum)}</span>
          <span>{number(minimum)}</span>
        </div>
        <svg
          viewBox="0 0 1000 180"
          preserveAspectRatio="none"
          className="h-44 min-w-0 flex-1 border-b text-primary"
        >
          {days.map((day, index) =>
            day.low == null || day.high == null ? null : (
              <rect
                key={day.day}
                x={((index + 0.15) * 1000) / days.length}
                y={y(day.high)}
                width={Math.max(0.5, (0.7 * 1000) / days.length)}
                height={Math.max(2, y(day.low) - y(day.high))}
                rx="1"
                fill="currentColor"
              >
                <title>
                  {day.day}: {number(day.low)}–{number(day.high)} {unit}
                </title>
              </rect>
            )
          )}
        </svg>
      </div>
      <div className="flex justify-between gap-2 text-xs text-muted-foreground tabular-nums">
        <span>{days[0].day}</span>
        <span>{days[Math.floor((days.length - 1) / 2)].day}</span>
        <span>{days.at(-1)?.day}</span>
      </div>
      <p className="text-xs text-muted-foreground">
        {t("trendsChartHelp", {
          count: number(days.length),
          missing: number(gapCount),
        })}
      </p>
    </figure>
  )
}
