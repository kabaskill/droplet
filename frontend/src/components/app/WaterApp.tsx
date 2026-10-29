import { useI18n } from "@/i18n/use-i18n"
import { LanguagePicker } from "@/i18n/LanguagePicker"
import { useEffect, useState } from "react"
import { Link, useNavigate, useRouterState } from "@tanstack/react-router"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useAuthStore } from "@/features/auth/auth-store"
import { openKeycloakAccount } from "@/features/auth/keycloak"
import { WaterMap } from "@/components/app/WaterMap"
import { WaterHistory } from "@/components/app/WaterHistory"
import {
  waterRequest,
  WATER_VIEW_VERSION,
  type SavedPlace,
  type WaterRegion,
} from "@/services/water-api"
import { WaterSidebar } from "@/components/app/WaterSidebar"
import {
  SidebarProvider,
  SidebarInset,
  SidebarTrigger,
  useSidebar,
} from "@/components/ui/sidebar"
import { useAppStore } from "@/stores/app-store"
import "./water.css"

export function WaterApp() {
  const open = useAppStore((state) => state.sidebarOpen)
  const setOpen = useAppStore((state) => state.setSidebarOpen)
  return (
    <SidebarProvider className="water-app" open={open} onOpenChange={setOpen}>
      <WaterWorkspace />
    </SidebarProvider>
  )
}

function WaterWorkspace() {
  const { t, number, placeName, condition, locale } = useI18n()
  const { setOpenMobile } = useSidebar()
  const navigate = useNavigate()
  const path = useRouterState({ select: (state) => state.location.pathname })
  const auth = useAuthStore()
  const client = useQueryClient()
  const [search, setSearch] = useState("")
  const selection = useRouterState({
    select: (state) => (state.location.search as { place?: string }).place,
  })
  const regions = useQuery({
    queryKey: ["water-regions", WATER_VIEW_VERSION],
    queryFn: ({ signal }) =>
      waterRequest<WaterRegion[]>("/regions", false, undefined, signal),
    refetchInterval: 60000,
  })
  const places = useQuery({
    queryKey: ["water-places", auth.user?.subject, WATER_VIEW_VERSION],
    queryFn: ({ signal }) =>
      waterRequest<SavedPlace[]>("/places", true, undefined, signal),
    enabled: auth.status === "authenticated",
  })
  useEffect(() => {
    return () => {
      void client.cancelQueries({
        predicate: (query) =>
          query.queryKey[0] === "water-places" ||
          query.queryKey[0] === "water-history",
      })
      client.removeQueries({
        predicate: (query) =>
          query.queryKey[0] === "water-places" ||
          query.queryKey[0] === "water-history",
      })
    }
  }, [auth.user?.subject, auth.status, client])
  const save = useMutation({
    mutationFn: ({
      id,
      remove,
      isDefault,
    }: {
      id: string
      remove?: boolean
      isDefault?: boolean
    }) =>
      waterRequest(`/places/${id}`, true, {
        method: remove ? "DELETE" : "PUT",
        body: remove
          ? undefined
          : JSON.stringify({ isDefault: isDefault ?? false }),
      }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["water-places"] })
    },
  })
  const all = regions.data ?? []
  const saved = auth.status === "authenticated" ? (places.data ?? []) : []
  const selectedId =
    selection ?? saved.find((place) => place.isDefault)?.regionId ?? null
  const selected = all.find(
    (region) => region.discoveryRegion.id === selectedId
  )
  const filtered = all.filter(
    (region) =>
      (path !== "/places" ||
        saved.some((place) => place.regionId === region.discoveryRegion.id)) &&
      [
        region.discoveryRegion.name,
        placeName(region.discoveryRegion.id, region.discoveryRegion.name),
        region.water.station?.name,
        region.water.station?.waterBody,
      ]
        .join(" ")
        .toLocaleLowerCase(locale)
        .includes(search.toLocaleLowerCase(locale))
  )
  const select = (id: string) => {
    setOpenMobile(false)
    void navigate({
      to: path === "/places" ? "/places" : "/",
      search: { place: id },
    })
  }
  const toggleSave = (id: string) => {
    if (auth.status !== "authenticated") void auth.login()
    else
      save.mutate({ id, remove: saved.some((place) => place.regionId === id) })
  }
  return (
    <>
      <WaterSidebar
        path={path}
        search={search}
        onSearch={setSearch}
        refreshing={regions.isFetching}
        onRefresh={() => void regions.refetch()}
      >
        {regions.isPending ? (
          <p className="empty-history" role="status">
            {t("loadingPlaces")}
          </p>
        ) : path === "/places" && auth.status !== "authenticated" ? (
          <div className="empty-history">
            <button
              className="primary-button"
              onClick={() => void auth.login()}
            >
              {t("signInSave")}
            </button>
          </div>
        ) : places.isError && path === "/places" ? (
          <p className="empty-history" role="alert">
            {t("placesLoadError")}
            <button onClick={() => void places.refetch()}>{t("retry")}</button>
          </p>
        ) : filtered.length === 0 ? (
          <p className="empty-history">
            {search ? t("noMatches") : t("saveHint")}
          </p>
        ) : (
          filtered.map((region) => (
            <button
              key={region.discoveryRegion.id}
              className={`place-row ${region.discoveryRegion.id === selectedId ? "active" : ""}`}
              aria-pressed={region.discoveryRegion.id === selectedId}
              onClick={() => select(region.discoveryRegion.id)}
            >
              <span className="place-row-title">
                {placeName(
                  region.discoveryRegion.id,
                  region.discoveryRegion.name
                )}
                <span>
                  {region.water.levelCm === null ? (
                    "—"
                  ) : (
                    <>
                      {number(region.water.levelCm)} <small>cm</small>
                    </>
                  )}
                </span>
              </span>
              <span className="place-station">
                {region.water.station?.name ?? t("noGauge")}
              </span>
              <span
                className={`condition condition-${region.water.status === "current" ? region.water.condition : "unknown"}`}
              >
                {condition(region.water)}
              </span>
            </button>
          ))
        )}
      </WaterSidebar>
      <SidebarInset className="water-main">
        <div className="water-mobile-toolbar">
          <SidebarTrigger />
          <span>Droplet</span>
          <div className="ml-auto">
            <LanguagePicker />
          </div>
        </div>
        {path === "/account" ? (
          <Account />
        ) : (
          <>
            {regions.isError && (
              <div className="water-alert" role="alert">
                {regions.data ? t("updateError") : t("observationsError")}
                <button onClick={() => void regions.refetch()}>
                  {t("tryAgain")}
                </button>
              </div>
            )}
            {auth.error && (
              <div className="water-alert" role="alert">
                {t(auth.error)}
              </div>
            )}
            {save.isError && (
              <div className="water-alert" role="alert">
                {t("placesSaveError")}
              </div>
            )}
            <div
              className={`water-workspace ${selected ? "has-selection" : ""}`}
            >
              <div className="map-container">
                <WaterMap regions={all} selected={selectedId} select={select} />
              </div>
              {selected && (
                <aside
                  className="water-detail"
                  aria-label={t("placeObservations", {
                    place: placeName(
                      selected.discoveryRegion.id,
                      selected.discoveryRegion.name
                    ),
                  })}
                >
                  <button
                    className="detail-close"
                    aria-label={t("closeDetails")}
                    onClick={() => {
                      void navigate({
                        to: path === "/places" ? "/places" : "/",
                        search: { place: "" },
                      })
                    }}
                  >
                    ×
                  </button>
                  <div className="eyebrow">
                    {placeName(
                      selected.discoveryRegion.id,
                      selected.discoveryRegion.name
                    )}
                  </div>
                  <h2>
                    {selected.water.station?.name ??
                      placeName(
                        selected.discoveryRegion.id,
                        selected.discoveryRegion.name
                      )}
                  </h2>
                  <p className="river-name">
                    {selected.water.station?.waterBody ?? t("waterUnavailable")}
                  </p>
                  <button
                    className="save-button"
                    disabled={save.isPending}
                    onClick={() => toggleSave(selected.discoveryRegion.id)}
                  >
                    {saved.some(
                      (place) => place.regionId === selected.discoveryRegion.id
                    )
                      ? t("savedPlace")
                      : t("savePlace")}
                  </button>
                  {saved.some(
                    (place) => place.regionId === selected.discoveryRegion.id
                  ) && (
                    <button
                      className="text-button default-button"
                      disabled={
                        save.isPending ||
                        saved.some(
                          (place) =>
                            place.regionId === selected.discoveryRegion.id &&
                            place.isDefault
                        )
                      }
                      onClick={() =>
                        save.mutate({
                          id: selected.discoveryRegion.id,
                          isDefault: true,
                        })
                      }
                    >
                      {saved.some(
                        (place) =>
                          place.regionId === selected.discoveryRegion.id &&
                          place.isDefault
                      )
                        ? t("defaultPlace")
                        : t("makeDefault")}
                    </button>
                  )}
                  <WaterReading region={selected} />
                  <WaterHistory
                    key={selected.discoveryRegion.id}
                    region={selected}
                  />
                  <details className="reading-details">
                    <summary>{t("aboutMeasurements")}</summary>
                    <p>{t("gaugeExplanation")}</p>
                    <p>{t("referenceExplanation")}</p>
                    {selected.water.tidal && <p>{t("tidalExplanation")}</p>}
                    <p>{t("rainExplanation")}</p>
                    {selected.water.source && (
                      <a
                        href={selected.water.source.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {t("gaugeSource")}
                      </a>
                    )}
                    {selected.rainfall.source && (
                      <a
                        href={selected.rainfall.source.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {t("rainSource")}
                      </a>
                    )}
                  </details>
                </aside>
              )}
            </div>
          </>
        )}
      </SidebarInset>
    </>
  )
}

function WaterReading({ region }: { region: WaterRegion }) {
  const { t, number, unit, time, relative, condition, timeZone } = useI18n()
  const { water, rainfall, change24h } = region
  const mean = water.meanComparison
  return (
    <>
      <p className="quiet">{t("timeZone", { zone: timeZone })}</p>
      <section className="water-reading">
        <div className="section-heading">
          <h3>{t("gaugeLevel")}</h3>
          <span
            className={`condition condition-${water.status === "current" ? water.condition : "unknown"}`}
          >
            {condition(water)}
          </span>
        </div>
        <div className="reading-number">
          {water.levelCm === null ? "—" : number(water.levelCm)} <span>cm</span>
        </div>
        <p className="observation-time">
          {water.observedAt
            ? t(water.status === "stale" ? "lastObservedAt" : "observedAt", {
                time: time(water.observedAt),
                relative: relative(water.observedAt),
              })
            : t("noMeasurement")}
        </p>
        {mean ? (
          <div className="mean-comparison">
            <strong>
              {mean.differenceCm === 0
                ? t("meanEqual")
                : t(mean.differenceCm < 0 ? "meanBelow" : "meanAbove", {
                    value: unit(Math.abs(mean.differenceCm), "centimeter"),
                  })}
            </strong>
            <span>
              {mean.periodStart && mean.periodEnd
                ? t("publishedMeanPeriod", {
                    value: unit(mean.meanCm, "centimeter"),
                    start: mean.periodStart.slice(0, 4),
                    end: mean.periodEnd.slice(0, 4),
                  })
                : t("publishedMean", {
                    value: unit(mean.meanCm, "centimeter"),
                  })}
            </span>
          </div>
        ) : (
          water.levelCm !== null && <p className="quiet">{t("noMean")}</p>
        )}
        <p className="daily-change">
          {change24h
            ? t(
                change24h.deltaCm > 0
                  ? "changeUp"
                  : change24h.deltaCm < 0
                    ? "changeDown"
                    : "changeSame",
                {
                  value: unit(Math.abs(change24h.deltaCm), "centimeter"),
                  period: unit(change24h.elapsedHours, "hour"),
                }
              )
            : t("noChange")}
        </p>
      </section>
      <section className="rain-reading">
        <div>
          <h3>{t("rainfall24")}</h3>
          <div className="rain-number">
            {rainfall.totalMm === null ? "—" : number(rainfall.totalMm)}{" "}
            <span>mm</span>
          </div>
        </div>
        <div>
          <p>{rainfall.station?.name ?? t("noCompleteObservation")}</p>
          <p className="quiet">
            {rainfall.windowEnd
              ? t(rainfall.status === "stale" ? "lastWindow" : "window", {
                  start: time(rainfall.windowStart),
                  end: time(rainfall.windowEnd),
                })
              : t("unavailable")}
          </p>
        </div>
      </section>
    </>
  )
}

function Account() {
  const { t } = useI18n()
  const auth = useAuthStore()
  return (
    <section className="water-account">
      <h1>{t("account")}</h1>
      {auth.error && <p role="alert">{t(auth.error)}</p>}
      {auth.status === "authenticated" ? (
        <>
          <div className="account-card">
            <h2>{t("yourAccount")}</h2>
            <p>{auth.user?.email ?? auth.user?.name}</p>
            <div className="account-actions">
              {auth.mode === "keycloak" && (
                <button
                  className="primary-button"
                  onClick={() =>
                    void openKeycloakAccount(auth.config).catch(() =>
                      useAuthStore.setState({ error: "accountFailed" })
                    )
                  }
                >
                  {t("manageProfile")}
                </button>
              )}
              <button
                className="save-button"
                onClick={() => void auth.logout()}
              >
                {t("signOut")}
              </button>
            </div>
          </div>
          <Link to="/places" className="text-button">
            {t("openPlaces")}
          </Link>
        </>
      ) : (
        <button
          className="primary-button"
          disabled={auth.status === "loading"}
          onClick={() => void auth.login()}
        >
          {t("signInCreate")}
        </button>
      )}
    </section>
  )
}
