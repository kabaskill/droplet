export const topicKeys = {
  water: "cityRiverLevel",
  discharge: "cityRiverFlow",
  rainfall: "rainfall24",
  temperature: "temperature",
  air: "airQuality",
} as const

export const topicExplanationKeys = {
  air: "airQualityHelp",
  water: "gaugeLevelHelp",
  discharge: "dischargeHelp",
  rainfall: "rainfallHelp",
  temperature: "temperatureHelp",
} as const

export const airClassKeys = [
  "airVeryGood",
  "airGood",
  "airModerate",
  "airPoor",
  "airVeryPoor",
] as const
export const airTypeKeys: Record<
  string,
  "airBackground" | "airTraffic" | "airIndustry"
> = {
  background: "airBackground",
  traffic: "airTraffic",
  industry: "airIndustry",
}
export const airSettingKeys: Record<
  string,
  "airUrban" | "airSuburban" | "airRural"
> = {
  "urban area": "airUrban",
  "suburban area": "airSuburban",
  rural: "airRural",
  "rural regional": "airRural",
  "rural near city": "airRural",
  "rural remote": "airRural",
}
