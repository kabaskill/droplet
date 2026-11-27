import { useI18n } from "@/i18n/use-i18n"
import type { components } from "@/services/generated-schema"

// A reference distribution compares like-for-like individual readings. It is
// separate from daily extrema, which describe a different statistic.
export function SeasonalRange({
  comparison,
  value,
  unit,
}: {
  comparison: components["schemas"]["SeasonalComparison"]
  value: number
  unit: string
}) {
  const { t, number } = useI18n()
  const low = Math.min(comparison.lower, value)
  const high = Math.max(comparison.upper, value)
  const spread = high - low || 1
  const x = (item: number) => 5 + ((item - low) / spread) * 90
  return (
    <figure className="space-y-2 rounded-lg bg-muted/50 p-3">
      <figcaption className="text-xs font-medium">
        {t("assessmentSeasonalChart")}
      </figcaption>
      <svg
        viewBox="0 0 100 14"
        preserveAspectRatio="none"
        className="h-12 w-full text-primary"
        aria-hidden="true"
      >
        <line
          x1="5"
          x2="95"
          y1="7"
          y2="7"
          stroke="currentColor"
          strokeOpacity=".25"
          strokeWidth=".5"
        />
        <rect
          x={x(comparison.lower)}
          y="4"
          width={Math.max(0.4, x(comparison.upper) - x(comparison.lower))}
          height="6"
          rx=".7"
          fill="currentColor"
          fillOpacity=".25"
        />
        <line
          x1={x(comparison.median)}
          x2={x(comparison.median)}
          y1="3"
          y2="11"
          stroke="currentColor"
          strokeWidth=".5"
        />
        <line
          x1={x(value)}
          x2={x(value)}
          y1="1"
          y2="13"
          stroke="currentColor"
          strokeWidth="1.2"
        />
      </svg>
      <p className="text-xs text-muted-foreground">
        {t("assessmentRangeLegend")}
      </p>
      <p className="text-xs">
        {t("assessmentCurrentValue", { value: number(value), unit })}
      </p>
      <p className="text-xs text-muted-foreground">
        {t("assessmentRange", {
          low: number(comparison.lower),
          high: number(comparison.upper),
          median: number(comparison.median),
          unit,
        })}
      </p>
    </figure>
  )
}
