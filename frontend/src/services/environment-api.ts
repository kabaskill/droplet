import createClient from "openapi-fetch"
import type { paths } from "./generated-schema"

export const environmentalApi = createClient<paths>()

export function requireData<T>(result: { data?: T }): T {
  if (result.data === undefined) throw new Error("environment_data_unavailable")
  return result.data
}
