import { useI18n } from "@/i18n/use-i18n"
import { DisplayPreferences } from "@/i18n/DisplayPreferences"
import { useAuthStore } from "@/features/auth/auth-store"
import { useState, type ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import {
  ArrowDown01Icon,
  DropletIcon,
  MapsIcon,
  ChartLineData02Icon,
  Location01Icon,
  RefreshIcon,
  UserShieldIcon,
} from "@hugeicons/core-free-icons"
import { ProductIcon } from "@/components/app/ProductIcon"
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarHeader,
  SidebarInput,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  SidebarSeparator,
  SidebarTrigger,
  useSidebar,
} from "@/components/ui/sidebar"

const navigation = [
  { to: "/", label: "explore", icon: MapsIcon },
  { to: "/trends", label: "trends", icon: ChartLineData02Icon },
  { to: "/account", label: "account", icon: UserShieldIcon },
] as const

export function AppSidebar({
  path,
  place,
  onProtectedLink,
  search,
  onSearch,
  onSubmitSearch,
  refreshEnabled,
  refreshing,
  onRefresh,
  children,
}: {
  onProtectedLink?: (path: "/account") => void
  path: string
  place?: string | null
  search: string
  onSearch: (value: string) => void
  onSubmitSearch: () => void
  refreshEnabled: boolean
  refreshing: boolean
  onRefresh: () => void
  children: ReactNode
}) {
  const { t } = useI18n()
  const admin = useAuthStore((state) =>
    state.user?.role?.split(",").includes("admin")
  )
  const items = admin
    ? [
        ...navigation,
        { to: "/admin", label: "admin", icon: UserShieldIcon } as const,
      ]
    : navigation
  const [placesOpen, setPlacesOpen] = useState(true)
  const { setOpen, setOpenMobile, state } = useSidebar()
  return (
    <Sidebar
      collapsible="icon"
      className="[&_[data-slot=sidebar-inner]]:bg-sidebar"
    >
      <SidebarHeader className="bg-sidebar">
        <div className="flex items-center gap-2 px-2 py-1 group-data-[collapsible=icon]:justify-center">
          <Link
            to="/"
            className="flex items-center gap-2 group-data-[collapsible=icon]:hidden"
            onClick={() => setOpenMobile(false)}
          >
            <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <ProductIcon icon={DropletIcon} />
            </span>
            <span className="text-sm font-semibold">Droplet</span>
          </Link>
          <SidebarTrigger className="ml-auto group-data-[collapsible=icon]:ml-0" />
        </div>
      </SidebarHeader>
      <SidebarContent className="overflow-hidden bg-sidebar">
        <SidebarGroup>
          <nav aria-label={t("mainNavigation")}>
            <SidebarMenu>
              {items.map(({ to, label, icon }) => (
                <SidebarMenuItem key={to}>
                  <SidebarMenuButton
                    className="h-auto min-h-8 whitespace-normal [&>span:last-child]:overflow-visible [&>span:last-child]:whitespace-normal"
                    asChild
                    isActive={path === to}
                    tooltip={t(label)}
                  >
                    <Link
                      to={to}
                      search={
                        to === "/account" || to === "/admin"
                          ? {}
                          : { place: place ?? undefined }
                      }
                      aria-current={path === to ? "page" : undefined}
                      onClick={(event) => {
                        if (
                          onProtectedLink &&
                          to === "/account" &&
                          !event.metaKey &&
                          !event.ctrlKey &&
                          !event.shiftKey &&
                          !event.altKey
                        ) {
                          event.preventDefault()
                          onProtectedLink(to)
                        } else setOpenMobile(false)
                      }}
                    >
                      <ProductIcon icon={icon} />
                      <span>{t(label)}</span>
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </nav>
        </SidebarGroup>
        <SidebarSeparator />
        <SidebarGroup className="min-h-0 flex-1 overflow-hidden">
          <Collapsible
            open={placesOpen}
            onOpenChange={setPlacesOpen}
            className="flex max-h-full min-h-0 flex-col"
          >
            <SidebarMenu>
              <SidebarMenuItem>
                <CollapsibleTrigger asChild>
                  <SidebarMenuButton
                    className="h-auto min-h-8 whitespace-normal [&>span:last-child]:overflow-visible [&>span:last-child]:whitespace-normal"
                    tooltip={t("places")}
                    onClick={(event) => {
                      if (state === "collapsed") {
                        event.preventDefault()
                        setOpen(true)
                        setPlacesOpen(true)
                      }
                    }}
                  >
                    <ProductIcon icon={Location01Icon} />
                    <span>{t("places")}</span>
                    <ProductIcon
                      icon={ArrowDown01Icon}
                      className={`ml-auto transition-transform group-data-[collapsible=icon]:hidden ${placesOpen ? "" : "-rotate-90"}`}
                      size={14}
                    />
                  </SidebarMenuButton>
                </CollapsibleTrigger>
              </SidebarMenuItem>
            </SidebarMenu>
            <CollapsibleContent className="flex min-h-0 flex-col group-data-[collapsible=icon]:hidden">
              <form
                role="search"
                className="px-1 pt-2 pb-3"
                onSubmit={(event) => {
                  event.preventDefault()
                  onSubmitSearch()
                }}
              >
                <SidebarInput
                  type="search"
                  enterKeyHint="search"
                  aria-label={t("searchPlaces")}
                  placeholder={t("searchPlaceholder")}
                  value={search}
                  onChange={(event) => onSearch(event.target.value)}
                />
              </form>
              <div className="min-h-0 overflow-y-auto overscroll-contain">
                {children}
              </div>
            </CollapsibleContent>
          </Collapsible>
        </SidebarGroup>
      </SidebarContent>
      <SidebarFooter className="bg-sidebar">
        <div className="group-data-[collapsible=icon]:hidden">
          <DisplayPreferences />
        </div>
        <SidebarSeparator />
        <SidebarMenuButton
          className="h-auto min-h-8 whitespace-normal [&>span:last-child]:overflow-visible [&>span:last-child]:whitespace-normal"
          disabled={!refreshEnabled || refreshing}
          onClick={onRefresh}
          tooltip={t("refreshObservations")}
        >
          <ProductIcon
            icon={RefreshIcon}
            className={refreshing ? "animate-spin" : ""}
          />
          <span>{t(refreshing ? "updating" : "refresh")}</span>
        </SidebarMenuButton>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
