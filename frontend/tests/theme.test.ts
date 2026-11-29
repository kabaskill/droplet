import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import {
  measurementColorTokens,
  stationMeasurement,
} from "../src/components/app/measurement-theme.ts"
import type { NearbyStation } from "../src/services/discovery-api.ts"

const css = readFileSync(new URL("../src/index.css", import.meta.url), "utf8")
const tokens = (selector: string) => {
  const body = css.match(new RegExp(`${selector} \\{([^}]+)\\}`))![1]
  return Object.fromEntries(
    [...body.matchAll(/(--[\w-]+):\s*(#[\da-f]{6});/gi)].map((match) => [
      match[1],
      match[2],
    ])
  )
}
const rgb = (hex: string) =>
  [1, 3, 5].map((offset) => parseInt(hex.slice(offset, offset + 2), 16) / 255)
const luminance = (channels: number[]) =>
  channels
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
    .reduce(
      (sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index],
      0
    )
const contrast = (a: number[], b: number[]) => {
  const x = luminance(a),
    y = luminance(b)
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05)
}
const mix = (a: number[], b: number[], weight: number) =>
  a.map((v, index) => v * weight + b[index] * (1 - weight))

for (const [name, selector] of [
  ["light", ":root"],
  ["dark", "\\.dark"],
]) {
  const theme = tokens(selector)
  test(`${name} measurement text and buttons have readable contrast`, () => {
    for (const token of new Set(Object.values(measurementColorTokens))) {
      const color = rgb(theme[token])
      for (const surface of ["--background", "--card", "--sidebar"]) {
        assert.ok(
          contrast(color, rgb(theme[surface])) >= 4.5,
          `${token} on ${surface}`
        )
      }
      assert.ok(
        contrast(color, rgb(theme["--measurement-contrast"])) >= 4.5,
        `${token} button text`
      )
      assert.ok(
        contrast(color, mix(color, rgb(theme["--card"]), 0.1)) >= 4.5,
        `${token} selected control`
      )
    }
  })
  test(`${name} metric identities have distinct colours and neutral text stays readable`, () => {
    const metrics = [
      "water",
      "discharge",
      "rainfall",
      "temperature",
      "pm25",
      "pm10",
      "no2",
      "o3",
    ] as const
    assert.equal(
      new Set(metrics.map((id) => theme[measurementColorTokens[id]])).size,
      metrics.length
    )
    for (const surface of ["--background", "--card", "--sidebar"]) {
      assert.ok(
        contrast(rgb(theme["--foreground"]), rgb(theme[surface])) >= 4.5
      )
      assert.ok(
        contrast(rgb(theme["--muted-foreground"]), rgb(theme[surface])) >= 4.5
      )
    }
  })
}

test("mixed stations do not imply a single measurement; a topic selects its actual colour", () => {
  const weather = { products: ["temperature", "rainfall"] } as NearbyStation
  assert.equal(stationMeasurement(weather, "all"), "mixed")
  assert.equal(stationMeasurement(weather, "temperature"), "temperature")
  assert.equal(stationMeasurement(weather, "rainfall"), "rainfall")
  assert.equal(
    stationMeasurement({ products: ["air"] } as NearbyStation, "all"),
    "air"
  )
})
