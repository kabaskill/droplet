/** City selections only: polling, refreshes and cache warming never count as visits. */
export function recordCityVisit(placeId: string) {
  try {
    const key = "droplet-city-visit-session"
    let sessionId = sessionStorage.getItem(key)
    if (!sessionId) {
      sessionId = crypto.randomUUID()
      sessionStorage.setItem(key, sessionId)
    }
    void fetch(
      `/api/discovery/locations/${encodeURIComponent(placeId)}/visit`,
      {
        method: "POST",
        credentials: "omit",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sessionId }),
        signal: AbortSignal.timeout(5_000),
      }
    ).catch(() => {
      // Optional, anonymous cache-demand signal; selection remains usable offline.
    })
  } catch {
    // Storage can be disabled. Do not generate a new identity for every render.
  }
}
