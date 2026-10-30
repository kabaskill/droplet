import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import {
  discoveryRequest,
  type Location,
  type Discovery,
} from "@/services/discovery-api"
export function CityResults({
  search,
  select,
  savedIds = [],
}: {
  search: string
  select: (id: string) => void
  savedIds?: string[]
}) {
  const { t } = useI18n()
  const [query, setQuery] = useState(search)
  useEffect(() => {
    const timer = setTimeout(() => setQuery(search), 250)
    return () => clearTimeout(timer)
  }, [search])
  const result = useQuery({
    queryKey: ["city-search", query],
    queryFn: ({ signal }) =>
      discoveryRequest<{ places: Location[] }>(
        `/search?q=${encodeURIComponent(query)}`,
        signal
      ),
    enabled: query.trim().length >= 2,
    staleTime: 86400000,
  })
  return (
    <section aria-label={t("cityResults")} aria-live="polite">
      {query.trim().length >= 2 && (
        <>
          <h3 className="city-results-heading">{t("cityResults")}</h3>
          {result.isPending ? (
            <p>{t("loadingPlaces")}</p>
          ) : result.isError ? (
            <p role="alert">{t("citySearchError")}</p>
          ) : result.data?.places.length === 0 ? (
            <p>{t("noMatches")}</p>
          ) : (
            result.data?.places.map((p) => (
              <button
                className="place-row"
                key={p.id}
                onClick={() => select(p.id)}
              >
                <strong>{p.name}</strong>
                <span>
                  {[
                    p.municipality !== p.name ? p.municipality : "",
                    p.district,
                    p.state,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </button>
            ))
          )}
        </>
      )}
      {query.trim().length >= 2 && (
        <p className="geography-attribution">
          © <a href="https://www.bkg.bund.de">BKG</a> 2026 · GN250 ·{" "}
          <a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>
        </p>
      )}
      {savedIds.map((id) => (
        <SavedCity key={id} id={id} select={select} />
      ))}
    </section>
  )
}
function SavedCity({
  id,
  select,
}: {
  id: string
  select: (id: string) => void
}) {
  const { t } = useI18n()
  const q = useQuery({
    queryKey: ["city-saved-label", id],
    queryFn: ({ signal }) =>
      discoveryRequest<Discovery>(
        `/locations/${encodeURIComponent(id)}?metadata=1`,
        signal
      ),
    staleTime: 86400000,
  })
  return (
    <button className="place-row" onClick={() => select(id)}>
      {q.data?.place.name ?? t("savedPlace")}
      <span>
        {q.data ? [q.data.place.district, q.data.place.state].join(" · ") : id}
      </span>
    </button>
  )
}
