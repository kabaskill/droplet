import test from "node:test"
import assert from "node:assert/strict"
import { chartDays } from "../src/components/app/history-chart.ts"

function bucket(day: string, total: number | null = 0) {
  return {
    day: `${day}T00:00:00Z`,
    minimum: -2,
    maximum: 3,
    total,
    samples: 24,
    all_validated: true,
    gauge_zero: null,
    station_configuration: null,
  }
}

test("a 365-day selection keeps the full calendar range and trailing gaps", () => {
  const days = chartDays(
    [bucket("2026-01-01")],
    "2026-01-01T00:00:00Z",
    "2026-12-31T12:00:00Z",
    false
  )
  assert.equal(days.length, 365)
  assert.equal(days[0].day, "2026-01-01")
  assert.equal(days[0].low, -2)
  assert.equal(days.at(-1)?.day, "2026-12-31")
  assert.equal(days.at(-1)?.high, null)
})

test("zero rainfall stays a measurement and incomplete totals stay gaps", () => {
  const days = chartDays(
    [bucket("2026-01-01", 0), bucket("2026-01-02", null)],
    "2026-01-01T00:00:00Z",
    "2026-01-03T23:00:00Z",
    true
  )
  assert.equal(days[0].low, 0)
  assert.equal(days[0].high, 0)
  assert.equal(days[1].low, null)
  assert.equal(days[1].high, null)
  assert.equal(days[2].high, null)
})

test("UTC boundaries keep calendar days stable across daylight saving changes", () => {
  const days = chartDays(
    [],
    "2026-10-24T00:00:00Z",
    "2026-10-26T23:00:00Z",
    false
  )
  assert.deepEqual(
    days.map((day) => day.day),
    ["2026-10-24", "2026-10-25", "2026-10-26"]
  )
})
