export const pollutantKeys = {
  pm25: "airPM25",
  pm10: "airPM10",
  no2: "airNO2",
  o3: "airO3",
} as const
export type Pollutant = keyof typeof pollutantKeys
