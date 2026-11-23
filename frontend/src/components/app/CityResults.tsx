import { useEffect, useState } from "react"
import { queryOptions, useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import {
  discoveryRequest,
  placeContext,
  type Location,
} from "@/services/discovery-api"
import type { RenderPlaceActions } from "./PlaceActions"
import type { SavedPlace } from "@/services/water-api"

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
  saved,
  selected,
  renderActions,
}: {
  search: string
  select: (id: string) => void
  saved: SavedPlace[]
  renderActions: RenderPlaceActions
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
  const searching = search.trim().length >= 2
  const waiting = searching && query.trim() !== search.trim()
  const rows = searching
    ? waiting
      ? []
      : (result.data?.places ?? [])
    : saved.flatMap((place) =>
        place.name && place.regionId.startsWith("bkg:")
          ? [{ ...place, id: place.regionId, name: place.name }]
          : []
      )
  return (
    <section aria-label={t("cityResults")} aria-live="polite">
      {searching && <h3 className="p-2.5 text-xs">{t("cityResults")}</h3>}
      {searching &&
        (waiting || result.isPending ? (
          <p>{t("loadingPlaces")}</p>
        ) : result.isError ? (
          <p role="alert">{t("citySearchError")}</p>
        ) : (
          rows.length === 0 && <p>{t("noMatches")}</p>
        ))}
      {rows.map((place) => {
        const context = placeContext(place)
        return (
          <div
            key={place.id}
            data-place-row=""
            data-selected={place.id === selected}
            className="flex items-center gap-1 rounded-md border-l-[3px] border-transparent pr-1 focus-within:bg-sidebar-accent hover:bg-sidebar-accent data-[selected=true]:border-l-primary data-[selected=true]:bg-sidebar-accent"
          >
            <button
              className="min-w-0 flex-1 rounded-md px-2 py-3 text-left focus-visible:outline-ring"
              aria-pressed={place.id === selected}
              onClick={() => select(place.id)}
            >
              <strong className="block">{place.name}</strong>
              {context && (
                <span className="block text-xs text-muted-foreground">
                  {context}
                </span>
              )}
            </button>
            {renderActions(place, "sidebar")}
          </div>
        )
      })}
    </section>
  )
}
