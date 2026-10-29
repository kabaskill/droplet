import test from "node:test"
import assert from "node:assert/strict"
import { en, de } from "../src/i18n/messages.ts"
import { formatters, initialLocale, translate } from "../src/i18n/core.ts"

const now = Date.parse("2026-10-28T10:30:00Z")
const english = formatters("en", "Europe/Berlin", now)
const german = formatters("de", "Europe/Berlin", now)

test("complete catalogues preserve interpolation parameters", () => {
  assert.deepEqual(Object.keys(en).sort(), Object.keys(de).sort())
  const params = (text: string) =>
    [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()
  for (const key of Object.keys(en) as Array<keyof typeof en>) {
    assert.ok(de[key].trim(), key)
    assert.deepEqual(params(en[key]), params(de[key]), key)
  }
})
test("preference wins, supported browser languages follow in order, English is fallback", () => {
  assert.equal(initialLocale("de", ["en-US"]), "de")
  assert.equal(initialLocale("en", ["de-DE"]), "en")
  assert.equal(initialLocale(null, ["fr", "de-AT", "en"]), "de")
  assert.equal(initialLocale("bad", ["en-GB", "de"]), "en")
  assert.equal(initialLocale(null, ["fr"]), "en")
  assert.equal(initialLocale(null, []), "en")
})
test("missing translations fall back to English and unknown keys remain diagnosable", () => {
  assert.equal(
    translate("de", "observedAt", { time: "T", relative: "R" }, {}),
    "Observed T · R"
  )
  assert.equal(translate("de", "missing-key", {}, {}), "missing-key")
})
test("numbers and units preserve zero, sign and language conventions", () => {
  assert.equal(english.number(1234.5), "1,234.5")
  assert.equal(german.number(1234.5), "1.234,5")
  assert.equal(german.number(0), "0")
  assert.equal(german.number(-12.5), "-12,5")
  assert.match(german.unit(1, "hour"), /1 Stunde$/)
  assert.match(german.unit(2, "hour"), /2 Stunden$/)
  assert.match(english.unit(1, "hour"), /1 hour$/)
  assert.match(german.unit(0, "millimeter"), /0\s*mm$/)
})
test("dates include year and zone; changing language does not change timezone", () => {
  const stamp = "2026-10-28T10:00:00Z"
  assert.match(english.time(stamp), /2026.*11:00/)
  assert.match(german.time(stamp), /2026.*11:00/)
  assert.match(german.time(stamp), /MEZ/)
  assert.match(formatters("de", "UTC", now).time(stamp), /10:00/)
  assert.equal(german.time(null), "Nicht verfügbar")
  assert.equal(german.time("bad"), "Nicht verfügbar")
  assert.match(german.time(stamp, true), /2026/)
})
test("relative time and count plurals handle zero, one and many", () => {
  assert.equal(german.relative("2026-10-28T10:00:00Z"), "vor 30 Minuten")
  assert.equal(english.relative("2026-10-28T10:00:00Z"), "30 minutes ago")
  assert.equal(german.relative(null), "Nicht verfügbar")
  assert.match(
    german.plural("chart", 0, { metric: "M", unit: "cm" }),
    /0 Messpunkte$/
  )
  assert.match(
    german.plural("chart", 1, { metric: "M", unit: "cm" }),
    /1 Messpunkt$/
  )
  assert.match(english.plural("recentPoints", 2), /2 points/)
})
test("stale and absent evidence override condition labels; no fabricated condition", () => {
  assert.equal(
    german.condition({ status: "stale", condition: "low" }),
    "Zuletzt bekannter Messwert"
  )
  assert.equal(
    german.condition({ status: "unavailable", condition: "normal" }),
    "Wasserstand nicht verfügbar"
  )
  assert.equal(
    german.condition({ status: "current", condition: "unknown", tidal: true }),
    "Gezeitenpegel"
  )
  assert.equal(
    english.condition({ status: "current", condition: "unknown" }),
    "No condition reference"
  )
})
test("localized state names preserve source proper names and unknown identifiers", () => {
  assert.equal(german.placeName("bavaria", "Bavaria"), "Bayern")
  assert.equal(english.placeName("bavaria", "Bayern"), "Bavaria")
  assert.equal(german.placeName("station:123", "PASSAU DONAU"), "PASSAU DONAU")
})
