import { useI18n } from "@/i18n/use-i18n"
import { DisplayPreferences } from "@/i18n/DisplayPreferences"
import { useEffect, useRef, useState } from "react"
import { Link, useNavigate, useRouterState } from "@tanstack/react-router"
import {
  useMutation,
  useQuery,
  useQueryClient,
  useIsFetching,
} from "@tanstack/react-query"
import { useAuthStore } from "@/features/auth/auth-store"
import type { LoginIntent } from "@/features/auth/types"
import { SignInDialog } from "@/features/auth/SignInOptions"
import { openKeycloakAccount } from "@/features/auth/keycloak"
import { DiscoveryMap } from "@/components/app/DiscoveryMap"
import { CityResults, citySearchOptions } from "@/components/app/CityResults"
import {
  waterRequest,
  WATER_VIEW_VERSION,
  type SavedPlace,
} from "@/services/water-api"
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
  const refreshing = useIsFetching({ queryKey: ["city-discovery"] }) > 0
  const places = useQuery({
    queryKey: ["water-places", auth.user?.subject, WATER_VIEW_VERSION],
    queryFn: ({ signal }) =>
      waterRequest<SavedPlace[]>("/places", true, undefined, signal),
    enabled: auth.status === "authenticated",
  })
  useEffect(
    () => () => {
      void client.cancelQueries({ queryKey: ["water-places"] })
      client.removeQueries({ queryKey: ["water-places"] })
    },
    [auth.user?.subject, auth.status, client]
  )
  const saved = auth.status === "authenticated" ? (places.data ?? []) : []
  const selected =
    selection ??
    saved.find((p) => p.isDefault && p.regionId.startsWith("bkg:"))?.regionId ??
    null
  const cityId = selected?.startsWith("bkg:") ? selected : null
  const legacy = saved.filter((p) => !p.regionId.startsWith("bkg:"))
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
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["water-places"] })
    },
  })
  const mutatePlace = save.mutate
  useEffect(() => {
    const pending = useAuthStore.getState().pendingSave
    if (auth.status !== "authenticated" || !pending) return
    useAuthStore.setState({ pendingSave: null })
    if (pending === cityId) mutatePlace({ id: pending })
  }, [auth.status, auth.pendingSave, cityId, mutatePlace])
  const select = (id: string) => {
    searchIntent.current++
    setOpenMobile(false)
    void navigate({
      to: path === "/places" ? "/places" : "/",
      search: { place: id },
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
      to: path === "/places" ? "/places" : "/",
      search: { place: "" },
    })
  }
  return (
    <>
      <SignInDialog dialog={dialog} intent={loginIntent} />
      <AppSidebar
        path={path}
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
        refreshing={refreshing}
        onRefresh={() => {
          void client.invalidateQueries({ queryKey: ["city-discovery"] })
          void client.invalidateQueries({ queryKey: ["measurement-details"] })
          void client.invalidateQueries({ queryKey: ["environmental-sources"] })
        }}
      >
        <CityResults
          search={search}
          select={select}
          selected={cityId}
          savedIds={
            path === "/places"
              ? saved
                  .filter((p) => p.regionId.startsWith("bkg:"))
                  .map((p) => p.regionId)
              : []
          }
        />
        {path === "/places" && auth.status !== "authenticated" && (
          <button
            className="p-3 text-primary underline"
            onClick={() => requestLogin()}
          >
            {t("signInSave")}
          </button>
        )}
        {path === "/places" && places.isError && (
          <p role="alert" className="p-3">
            {t("placesLoadError")}{" "}
            <button onClick={() => void places.refetch()}>{t("retry")}</button>
          </p>
        )}
        {path === "/places" && legacy.length > 0 && (
          <div className="p-3 text-xs">
            <p>{t("legacyPlaces")}</p>
            {legacy.map((p) => (
              <button
                key={p.regionId}
                disabled={save.isPending}
                className="mt-2 block underline"
                onClick={() => save.mutate({ id: p.regionId, remove: true })}
              >
                {t("removeLegacyPlace", { place: p.regionId })}
              </button>
            ))}
          </div>
        )}
        {search.trim().length < 2 && (
          <p className="p-3 text-xs text-muted-foreground">
            {t("citySearchHint")}
          </p>
        )}
      </AppSidebar>
      <SidebarInset className="h-full min-h-0 min-w-0 overflow-hidden">
        <div className="flex h-12 shrink-0 items-center gap-2.5 border-b px-3 text-sm md:hidden">
          <SidebarTrigger />
          <span>Droplet</span>
          <div className="ml-auto">
            <DisplayPreferences />
          </div>
        </div>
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
          <Account requestLogin={() => requestLogin()} />
        ) : (
          <div className="min-h-0 flex-1 overflow-hidden">
            <DiscoveryMap
              selected={cityId}
              close={clear}
              isSaved={saved.some((p) => p.regionId === cityId)}
              isDefault={saved.some(
                (p) => p.regionId === cityId && p.isDefault
              )}
              makeDefault={() => {
                if (cityId) save.mutate({ id: cityId, isDefault: true })
              }}
              save={() => {
                if (auth.status !== "authenticated")
                  requestLogin({ savePlace: cityId ?? undefined })
                else if (cityId)
                  save.mutate({
                    id: cityId,
                    remove: saved.some((p) => p.regionId === cityId),
                  })
              }}
            />
          </div>
        )}
      </SidebarInset>
    </>
  )
}
function Account({ requestLogin }: { requestLogin: () => void }) {
  const { t } = useI18n()
  const auth = useAuthStore()
  return (
    <section className="mx-auto min-h-0 w-full max-w-[750px] overflow-y-auto overscroll-contain p-6 [overflow-wrap:anywhere] md:px-[30px] md:py-[70px] [&_h1]:my-[15px] [&_h1]:text-4xl [&_h1]:tracking-[-1px] [&>p]:mb-6 [&>p]:leading-[1.8] [&>p]:text-muted-foreground">
      <h1>{t("account")}</h1>
      {auth.error && <p role="alert">{t(auth.error)}</p>}
      {auth.status === "authenticated" ? (
        <>
          <div className="my-[30px] rounded-xl border border-border bg-card p-[25px] [&_h2]:mb-3 [&_h2]:text-lg">
            <h2>{t("yourAccount")}</h2>
            <p>{auth.user?.email ?? auth.user?.name}</p>
            <div className="flex flex-wrap items-baseline gap-3">
              {auth.mode === "keycloak" && (
                <button
                  className="mt-[15px] inline-block rounded-[7px] bg-primary px-[17px] py-3 text-xs text-primary-foreground"
                  onClick={() =>
                    void openKeycloakAccount(auth.config)
                      .then((opened) => {
                        if (!opened) {
                          auth.rejectSession("sessionExpired")
                          requestLogin()
                        }
                      })
                      .catch(() =>
                        useAuthStore.setState({ error: "accountFailed" })
                      )
                  }
                >
                  {t("manageProfile")}
                </button>
              )}
              <button
                className="mt-[15px] rounded-md border border-border bg-card px-[11px] py-[7px] text-[11px]"
                onClick={() => void auth.logout()}
              >
                {t("signOut")}
              </button>
            </div>
          </div>
          <Link
            to="/places"
            className="text-primary underline underline-offset-[3px]"
          >
            {t("openPlaces")}
          </Link>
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
