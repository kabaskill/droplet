import type { components } from "@/services/generated-schema"

type Bucket = components["schemas"]["TrendBucket"]
export const DAY_MS = 86_400_000

// Keep the requested calendar interval, including days without observations.
// A missing or incomplete rainfall day never becomes a zero-height measurement.
export function chartDays(
  buckets: Bucket[],
  start: string,
  end: string,
  totals: boolean
) {
  const first = Math.floor(Date.parse(start) / DAY_MS) * DAY_MS
  const last = Math.floor(Date.parse(end) / DAY_MS) * DAY_MS
  const byDay = new Map(
    buckets.map((bucket) => [Date.parse(bucket.day), bucket])
  )
  return Array.from(
    { length: Math.round((last - first) / DAY_MS) + 1 },
    (_, i) => {
      const stamp = first + i * DAY_MS
      const bucket = byDay.get(stamp)
      return {
        day: new Date(stamp).toISOString().slice(0, 10),
        low: totals
          ? bucket?.total == null
            ? null
            : 0
          : (bucket?.minimum ?? null),
        high: totals ? (bucket?.total ?? null) : (bucket?.maximum ?? null),
      }
    }
  )
}
