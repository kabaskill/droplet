import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import type { SavedPlace } from "@/services/water-api"

import { placeContext } from "@/services/discovery-api"

export function SavedPlaces({
  places,
  loading,
  failed,
  retry,
  busy,
  makeDefault,
  remove,
}: {
  places: SavedPlace[]
  loading: boolean
  failed: boolean
  retry: () => void
  busy: boolean
  makeDefault: (id: string) => void
  remove: (id: string) => void
}) {
  const { t, placeName } = useI18n()
  return (
    <section
      aria-labelledby="account-saved-places"
      className="rounded-xl border bg-card p-5 sm:p-6"
    >
      <h2 id="account-saved-places" className="mb-3 text-lg font-semibold">
        {t("savedPlaces")}
      </h2>
      {failed && (
        <p role="alert">
          {t("placesLoadError")}{" "}
          <Button variant="link" onClick={retry}>
            {t("retry")}
          </Button>
        </p>
      )}
      {loading && <p role="status">{t("loadingPlaces")}</p>}
      {!loading && !failed && !places.length && (
        <p className="text-sm text-muted-foreground">{t("saveHint")}</p>
      )}
      <ul className="divide-y">
        {places.map((place) => {
          const city = place.regionId.startsWith("bkg:")
          const name = place.name ?? placeName(place.regionId, place.regionId)
          const context = city ? placeContext(place) : t("legacySavedRegion")
          return (
            <li
              key={place.regionId}
              className="flex flex-wrap items-center justify-between gap-2 py-3"
            >
              <div className="min-w-0">
                <p className="font-medium">{name}</p>
                {context && (
                  <p className="text-xs text-muted-foreground">{context}</p>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {city &&
                  (place.isDefault ? (
                    <span className="px-2 text-xs font-medium text-primary">
                      {t("defaultPlace")}
                    </span>
                  ) : (
                    place.name && (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={busy}
                        aria-label={t("setDefaultNamed", { place: name })}
                        onClick={() => makeDefault(place.regionId)}
                      >
                        {t("makeDefault")}
                      </Button>
                    )
                  ))}
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={busy}
                  aria-label={t("removeSavedNamed", { place: name })}
                  onClick={() => remove(place.regionId)}
                >
                  {t("removeSaved")}
                </Button>
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
