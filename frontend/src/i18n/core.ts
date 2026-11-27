import { de, en, stateNames, type MessageKey } from "./messages.ts"

export type Locale = "en" | "de"
export type Params = Record<string, string | number>
export const LANGUAGE_KEY = "droplet-language"
export function initialLocale(
  saved: string | null,
  languages: readonly string[]
): Locale {
  if (saved === "en" || saved === "de") return saved
  for (const language of languages) {
    const base = language.toLowerCase().split(/[-_]/)[0]
    if (base === "en" || base === "de") return base
  }
  return "en"
}

// English is the fallback for a missing catalogue entry. Unknown keys are visible
// to developers instead of disappearing. Domain/API state never holds this text.
export function translate(
  locale: Locale,
  key: string,
  params: Params = {},
  catalogue: Partial<Record<MessageKey, string>> = locale === "de" ? de : en
): string {
  const template =
    (catalogue as Partial<Record<string, string>>)[key] ??
    (en as Partial<Record<string, string>>)[key] ??
    key
  return template.replace(/\{(\w+)\}/g, (token, name: string) =>
    String(params[name] ?? token)
  )
}

export function formatters(locale: Locale, timeZone: string, now = Date.now()) {
  const number = (value: number) =>
    new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }).format(value)
  const t = (key: MessageKey, params?: Params) => translate(locale, key, params)
  const validDate = (value: string | null) =>
    value && Number.isFinite(Date.parse(value)) ? new Date(value) : null
  const time = (value: string | null, dateOnly = false) => {
    const date = validDate(value)
    return date
      ? new Intl.DateTimeFormat(locale, {
          timeZone,
          year: "numeric",
          month: "short",
          day: "numeric",
          ...(!dateOnly && {
            hour: "2-digit",
            minute: "2-digit",
            timeZoneName: "short",
          }),
        }).format(date)
      : t("unavailable")
  }
  const unit = (value: number, unit: "centimeter" | "millimeter" | "hour") =>
    new Intl.NumberFormat(locale, {
      style: "unit",
      unit,
      unitDisplay: unit === "hour" ? "long" : "short",
      maximumFractionDigits: 1,
    }).format(value)
  const relativeMinutes = (minutes: number) => {
    const [amount, unit] =
      Math.abs(minutes) < 60
        ? ([minutes, "minute"] as const)
        : Math.abs(minutes) < 1440
          ? ([minutes / 60, "hour"] as const)
          : ([minutes / 1440, "day"] as const)
    return new Intl.RelativeTimeFormat(locale, { numeric: "auto" }).format(
      Math.round(amount),
      unit
    )
  }
  const relative = (value: string | null) => {
    const date = validDate(value)
    return date
      ? relativeMinutes((date.getTime() - now) / 60000)
      : t("unavailable")
  }
  const plural = (
    key: "chart" | "recentPoints",
    count: number,
    params: Params = {}
  ) =>
    t(
      `${key}_${new Intl.PluralRules(locale).select(count) === "one" ? "one" : "other"}`,
      { ...params, count: number(count) }
    )
  const placeName = (id: string, fallback: string) =>
    stateNames[id]?.[locale === "de" ? 1 : 0] ?? fallback
  const condition = (water: {
    status: string
    condition: "low" | "normal" | "high" | "unknown"
    tidal?: boolean
  }) => {
    if (water.status === "unavailable") return t("conditionUnavailable")
    if (water.status === "stale") return t("conditionStale")
    return t(
      (
        {
          low: "conditionLow",
          normal: "conditionNormal",
          high: "conditionHigh",
          unknown: water.tidal ? "conditionTidal" : "conditionUnknown",
        } as const
      )[water.condition]
    )
  }
  return {
    t,
    number,
    time,
    unit,
    relative,
    relativeMinutes,
    plural,
    placeName,
    condition,
    timeZone,
    locale,
  }
}
