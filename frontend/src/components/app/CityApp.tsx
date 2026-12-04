import { recordCityVisit } from "@/services/city-visits"
import { useI18n } from "@/i18n/use-i18n"
import { DisplayPreferences } from "@/i18n/DisplayPreferences"
import { useEffect, useRef, useState, type ReactNode } from "react"
import { useNavigate, useRouterState } from "@tanstack/react-router"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useAuthStore } from "@/features/auth/auth-store"
import type { LoginIntent } from "@/features/auth/types"
import { SignInDialog } from "@/features/auth/SignInOptions"
import { AccountProfile } from "@/features/auth/AccountProfile"
import { Button } from "@/components/ui/button"
import {
  cityOverviewQuery,
  type Discovery,
  type Topic,
} from "@/services/discovery-api"
import type { Pollutant } from "@/services/measurement-topics"
import { RefreshResult, compareReadings } from "./RefreshResult"
import { TrendsPage } from "./TrendsPage"
import { DiscoveryMap } from "@/components/app/DiscoveryMap"
import { CityResults, citySearchOptions } from "@/components/app/CityResults"
import {
  waterRequest,
  WATER_VIEW_VERSION,
  type SavedPlace,
} from "@/services/water-api"
import { PlaceActions, type RenderPlaceActions } from "./PlaceActions"
import { SavedPlaces } from "./SavedPlaces"
import { AppSidebar } from "@/components/app/AppSidebar"
import {
  SidebarProvider,
  SidebarInset,
  SidebarTrigger,
  useSidebar,
} from "@/components/ui/sidebar"
import { useAppStore } from "@/stores/app-store"

export function CityApp() {
  const open = useAppStore((state) => state.sidebarOpen)
  const setOpen = useAppStore((state) => state.setSidebarOpen)
  return (
    <SidebarProvider
      className="h-dvh min-h-0 overflow-hidden bg-background text-sm text-foreground"
      open={open}
      onOpenChange={setOpen}
    >
      <CityWorkspace />
    </SidebarProvider>
  )
}
function CityWorkspace() {
  const { t } = useI18n()
  const { setOpenMobile } = useSidebar()
  const navigate = useNavigate()
  const path = useRouterState({ select: (state) => state.location.pathname })
  const selection = useRouterState({
    select: (state) => (state.location.search as { place?: string }).place,
  })
  const auth = useAuthStore()
  const client = useQueryClient()
  const [search, setSearch] = useState("")
  const dialog = useRef<HTMLDialogElement>(null)
  const [loginIntent, setLoginIntent] = useState<LoginIntent>({})
  const requestLogin = (intent: LoginIntent = {}) => {
    setOpenMobile(false)
    setLoginIntent(intent)
    dialog.current?.showModal()
  }
  useEffect(() => {
    if (auth.status === "authenticated" && dialog.current?.open) {
      dialog.current.close()
      if (loginIntent.destination)
        void navigate({ to: loginIntent.destination })
    }
  }, [auth.status, loginIntent.destination, navigate])
  const searchIntent = useRef(0)
  useEffect(
    () => () => {
      searchIntent.current++
    },
    [path]
  )
  const places = useQuery({
    queryKey: ["water-places", auth.user?.subject, WATER_VIEW_VERSION],
    queryFn: ({ signal }) =>
      waterRequest<SavedPlace[]>("/places", true, undefined, signal),
    enabled: auth.status === "authenticated",
    gcTime: 0,
  })
  const saved = auth.status === "authenticated" ? (places.data ?? []) : []
  const selected =
    selection ??
    saved.find((p) => p.isDefault && p.regionId.startsWith("bkg:"))?.regionId ??
    null
  const cityId = selected?.startsWith("bkg:") ? selected : null
  const refresh = useMutation({
    mutationFn: async (place: string) => {
      const query = cityOverviewQuery(place)
      const previous = client.getQueryData<Discovery>(query.queryKey)
      const [latest] = await Promise.all([
        client.fetchQuery({ ...query, staleTime: 0 }),
        client.invalidateQueries(
          { queryKey: ["condition-assessment"] },
          { throwOnError: true }
        ),
        client.invalidateQueries(
          { queryKey: ["measurement-details"] },
          { throwOnError: true }
        ),
        client.invalidateQueries(
          { queryKey: ["environmental-sources"] },
          { throwOnError: true }
        ),
      ])
      return { latest, changed: compareReadings(previous, latest) }
    },
  })
  const refreshPlace = path === "/" || path === "/trends" ? cityId : null
  useEffect(() => {
    if (refreshPlace) recordCityVisit(refreshPlace)
  }, [refreshPlace])
  const refreshVisible = !!refreshPlace && refresh.variables === refreshPlace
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
      waterRequest(`/places/${encodeURIComponent(id)}`, true, {
        method: remove ? "DELETE" : "PUT",
        body: remove ? undefined : JSON.stringify({ isDefault }),
      }),
    onSuccess: () =>
      client.invalidateQueries({
        queryKey: ["water-places", auth.user?.subject],
      }),
  })
  const mutatePlace = save.mutate
  useEffect(() => {
    const pending = useAuthStore.getState().pendingSave
    if (auth.status !== "authenticated" || !pending) return
    useAuthStore.setState({ pendingSave: null })
    mutatePlace(pending)
  }, [auth.status, auth.pendingSave, mutatePlace])
  const select = (id: string) => {
    searchIntent.current++
    setOpenMobile(false)
    void navigate({
      to: path === "/trends" ? "/trends" : "/",
      search: (old: { topic?: Topic; pollutant?: Pollutant }) => ({
        place: id,
        ...(path === "/trends"
          ? { topic: old.topic, pollutant: old.pollutant }
          : {}),
      }),
    })
  }
  const submitSearch = async () => {
    const query = search.trim()
    if (query.length < 2) return
    const intent = ++searchIntent.current
    // Share the dropdown's cached or in-flight request, even during debounce.
    const result = await client
      .fetchQuery(citySearchOptions(query))
      .catch(() => null)
    const first = result?.places[0]
    if (first && intent === searchIntent.current) select(first.id)
  }
  const clear = () => {
    searchIntent.current++
    void navigate({
      to: "/",
      search: { place: "" },
    })
  }
  const savedById = new Map(saved.map((place) => [place.regionId, place]))
  const renderActions: RenderPlaceActions = (place, surface) => {
    const favorite = savedById.get(place.id)
    return (
      <PlaceActions
        key={place.id}
        name={place.name}
        surface={surface}
        saved={!!favorite}
        pinned={!!favorite?.isDefault}
        busy={
          save.isPending ||
          auth.status === "loading" ||
          (auth.status === "authenticated" && !places.data)
        }
        change={async (action) => {
          // An implicit selection follows the saved default. Capture the current
          // city (or the empty map) before an edit can change that default.
          if ((path === "/" || path === "/trends") && selection === undefined) {
            await navigate({
              to: path,
              search: (old: Record<string, unknown>) => ({
                ...old,
                place: selected ?? "",
              }),
              replace: true,
              resetScroll: false,
            })
          }
          if (auth.status !== "authenticated") {
            requestLogin({
              savePlace: {
                id: place.id,
                isDefault: action === "pin" ? true : undefined,
              },
            })
            return
          }
          save.mutate({
            id: place.id,
            remove: action === "remove",
            isDefault:
              action === "pin" ? true : action === "unpin" ? false : undefined,
          })
        }}
      />
    )
  }
  return (
    <>
      <SignInDialog dialog={dialog} intent={loginIntent} />
      <AppSidebar
        path={path}
        place={cityId}
        onProtectedLink={
          auth.status === "authenticated"
            ? undefined
            : (destination) => requestLogin({ destination })
        }
        search={search}
        onSearch={(value) => {
          searchIntent.current++
          setSearch(value)
        }}
        onSubmitSearch={() => void submitSearch()}
        refreshEnabled={!!refreshPlace}
        refreshing={refreshVisible && refresh.isPending}
        onRefresh={() => {
          if (refreshPlace) {
            setOpenMobile(false)
            refresh.mutate(refreshPlace)
          }
        }}
      >
        <CityResults
          search={search}
          select={select}
          selected={cityId}
          saved={saved}
          renderActions={renderActions}
        />
      </AppSidebar>
      <SidebarInset className="h-full min-h-0 min-w-0 overflow-hidden">
        <div className="flex h-12 shrink-0 items-center gap-2.5 border-b px-3 text-sm md:hidden">
          <SidebarTrigger />
          <span>Droplet</span>
          <div className="ml-auto">
            <DisplayPreferences />
          </div>
        </div>
        {refreshVisible && (
          <div className="absolute right-3 bottom-3 z-20 max-h-[40dvh] w-[min(22rem,calc(100%-1.5rem))] overflow-y-auto overscroll-contain rounded-xl border bg-popover p-3 text-sm text-popover-foreground shadow-lg sm:right-4 sm:bottom-4">
            {refresh.data ? (
              <RefreshResult result={refresh.data} dismiss={refresh.reset} />
            ) : (
              <div className="flex items-start justify-between gap-3">
                <p role="status">
                  {t(refresh.isError ? "refreshFailed" : "updating")}
                </p>
                {refresh.isError && (
                  <button
                    type="button"
                    aria-label={t("refreshDismiss")}
                    className="px-2"
                    onClick={refresh.reset}
                  >
                    ×
                  </button>
                )}
              </div>
            )}
          </div>
        )}
        {auth.error && (
          <p
            role="alert"
            className="shrink-0 bg-amber-100 p-3 text-amber-950 dark:bg-amber-950 dark:text-amber-100"
          >
            {t(auth.error)}
          </p>
        )}
        {save.isError && (
          <p
            role="alert"
            className="shrink-0 bg-amber-100 p-3 text-amber-950 dark:bg-amber-950 dark:text-amber-100"
          >
            {t("placesSaveError")}
          </p>
        )}
        {selected && !cityId && (
          <p
            role="status"
            className="shrink-0 bg-amber-100 p-3 text-amber-950 dark:bg-amber-950 dark:text-amber-100"
          >
            {t("legacyPlaces")}{" "}
            <button className="underline" onClick={clear}>
              {t("closeDetails")}
            </button>
          </p>
        )}
        {path === "/account" ? (
          <Account requestLogin={() => requestLogin()}>
            <SavedPlaces
              places={saved}
              loading={places.isPending}
              failed={places.isError}
              retry={() => void places.refetch()}
              busy={save.isPending}
              makeDefault={(id) => save.mutate({ id, isDefault: true })}
              remove={(id) => save.mutate({ id, remove: true })}
            />
          </Account>
        ) : path === "/trends" ? (
          <TrendsPage placeId={cityId} renderActions={renderActions} />
        ) : (
          <div className="min-h-0 flex-1 overflow-hidden">
            <DiscoveryMap
              selected={cityId}
              close={clear}
              renderActions={renderActions}
            />
          </div>
        )}
      </SidebarInset>
    </>
  )
}
function Account({
  requestLogin,
  children,
}: {
  requestLogin: () => void
  children: ReactNode
}) {
  const { t } = useI18n()
  const auth = useAuthStore()
  return (
    <section className="mx-auto min-h-0 w-full max-w-[750px] overflow-y-auto overscroll-contain p-6 [overflow-wrap:anywhere] md:px-[30px] md:py-[70px] [&_h1]:my-[15px] [&_h1]:text-4xl [&_h1]:tracking-[-1px] [&>p]:mb-6 [&>p]:leading-[1.8] [&>p]:text-muted-foreground">
      <h1>{t("account")}</h1>
      {auth.error && <p role="alert">{t(auth.error)}</p>}
      {auth.status === "authenticated" ? (
        <>
          <div className="my-[30px] rounded-xl border border-border bg-card p-5 sm:p-6 [&_h2]:mb-3 [&_h2]:text-lg">
            {auth.mode === "better-auth" && auth.user && auth.config ? (
              <AccountProfile
                key={auth.user.subject}
                subject={auth.user.subject}
              />
            ) : (
              <>
                <h2>{t("yourAccount")}</h2>
                <p>{auth.user?.email ?? auth.user?.name}</p>
              </>
            )}
            <div className="mt-6 flex flex-wrap items-center gap-3 border-t pt-4">
              <Button
                variant="destructive"
                size="lg"
                onClick={() => void auth.logout()}
              >
                {t("signOut")}
              </Button>
            </div>
          </div>
          {children}
        </>
      ) : (
        <button
          className="mt-[15px] inline-block rounded-[7px] bg-primary px-[17px] py-3 text-xs text-primary-foreground"
          disabled={auth.status === "loading"}
          onClick={requestLogin}
        >
          {t("signInCreate")}
        </button>
      )}
    </section>
  )
}
