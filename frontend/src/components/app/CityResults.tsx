import { useEffect, useState } from "react"
import { queryOptions, useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import {
  discoveryRequest,
  type Location,
  type Discovery,
} from "@/services/discovery-api"
export function citySearchOptions(query: string) {
  return queryOptions({
    queryKey: ["city-search", query],
    queryFn: ({ signal }) =>
      discoveryRequest<{ places: Location[] }>(
        `/search?q=${encodeURIComponent(query)}`,
        signal
      ),
    staleTime: 86400000,
  })
}

export function CityResults({
  search,
  select,
  savedIds = [],
  selected,
}: {
  search: string
  select: (id: string) => void
  savedIds?: string[]
  selected: string | null
}) {
  const { t } = useI18n()
  const [query, setQuery] = useState(search)
  useEffect(() => {
    const timer = setTimeout(() => setQuery(search), 250)
    return () => clearTimeout(timer)
  }, [search])
  const result = useQuery({
    ...citySearchOptions(query.trim()),
    enabled: query.trim().length >= 2,
  })
  return (
    <section aria-label={t("cityResults")} aria-live="polite">
      {query.trim().length >= 2 && (
        <>
          <h3 className="p-2.5 text-xs">{t("cityResults")}</h3>
          {result.isPending ? (
            <p>{t("loadingPlaces")}</p>
          ) : result.isError ? (
            <p role="alert">{t("citySearchError")}</p>
          ) : result.data?.places.length === 0 ? (
            <p>{t("noMatches")}</p>
          ) : (
            result.data?.places.map((p) => (
              <button
                className="flex w-full flex-col items-start gap-1 rounded-md border-l-[3px] border-transparent px-2.5 py-3 text-left hover:bg-accent aria-pressed:border-l-primary aria-pressed:bg-sidebar-accent [&_small]:text-[10px] [&_small]:font-normal [&_small]:text-muted-foreground"
                key={p.id}
                aria-pressed={p.id === selected}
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
        <p className="text-[10px] leading-[1.6] [&_a]:underline">
          © <a href="https://www.bkg.bund.de">BKG</a> 2026 · GN250 ·{" "}
          <a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>
        </p>
      )}
      {savedIds.map((id) => (
        <SavedCity key={id} id={id} select={select} selected={selected} />
      ))}
    </section>
  )
}
function SavedCity({
  selected,
  id,
  select,
}: {
  id: string
  selected: string | null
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
    <button
      className="flex w-full flex-col items-start gap-1 rounded-md border-l-[3px] border-transparent px-2.5 py-3 text-left hover:bg-accent aria-pressed:border-l-primary aria-pressed:bg-sidebar-accent [&_small]:text-[10px] [&_small]:font-normal [&_small]:text-muted-foreground"
      aria-pressed={id === selected}
      onClick={() => select(id)}
    >
      {q.data?.place.name ?? t("savedPlace")}
      <span>
        {q.data ? [q.data.place.district, q.data.place.state].join(" · ") : id}
      </span>
    </button>
  )
}
