import { useEffect, useState } from "react"
import { queryOptions, useQuery } from "@tanstack/react-query"
import { useI18n } from "@/i18n/use-i18n"
import {
  discoveryRequest,
  placeContext,
  type Location,
} from "@/services/discovery-api"
import { PinIcon, StarIcon } from "@hugeicons/core-free-icons"
import { ProductIcon } from "./ProductIcon"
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
}: {
  search: string
  select: (id: string) => void
  saved: SavedPlace[]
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
  const byId = new Map(saved.map((place) => [place.regionId, place]))
  const rows = searching
    ? waiting
      ? []
      : (result.data?.places ?? [])
    : saved
        .filter((place) => place.name && place.regionId.startsWith("bkg:"))
        .map((place) => ({ ...place, id: place.regionId }))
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
        const favorite = byId.get(place.id)
        const context = placeContext(place)
        return (
          <button
            className="flex w-full items-center gap-2 rounded-md border-l-[3px] border-transparent px-2.5 py-3 text-left hover:bg-accent aria-pressed:border-l-primary aria-pressed:bg-sidebar-accent"
            key={place.id}
            aria-pressed={place.id === selected}
            onClick={() => select(place.id)}
          >
            <span className="min-w-0 flex-1">
              <strong className="block">{place.name}</strong>
              {context && (
                <span className="block text-xs text-muted-foreground">
                  {context}
                </span>
              )}
            </span>
            {favorite && (
              <span
                role="img"
                aria-label={t("savedMarker")}
                title={t("savedMarker")}
                className="text-primary"
              >
                <ProductIcon icon={StarIcon} size={16} />
              </span>
            )}
            {favorite?.isDefault && (
              <span
                role="img"
                aria-label={t("defaultPlace")}
                title={t("defaultPlace")}
                className="text-primary"
              >
                <ProductIcon icon={PinIcon} size={16} />
              </span>
            )}
          </button>
        )
      })}
      {rows.length > 0 && (
        <p className="text-[10px] leading-[1.6] [&_a]:underline">
          © <a href="https://www.bkg.bund.de">BKG</a> 2026 · GN250 ·{" "}
          <a href="https://www.govdata.de/dl-de/by-2-0">dl-de/by-2-0</a>
        </p>
      )}
    </section>
  )
}
