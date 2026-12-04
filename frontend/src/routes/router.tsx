import { ErrorScreen } from "@/components/app/AppErrorBoundary"
import { NotFound } from "@/routes/NotFound"
import {
  lazyRouteComponent,
  createRootRoute,
  createRoute,
  createRouter,
  redirect,
} from "@tanstack/react-router"
import { CityApp } from "@/components/app/CityApp"
import type { Topic } from "@/services/discovery-api"
import { topicKeys } from "@/components/app/discovery-topics"
import { LoginPage } from "@/features/auth/LoginPage"
import { RootLayout } from "@/routes/RootLayout"
const rootRoute = createRootRoute({
  component: RootLayout,
  errorComponent: ErrorScreen,
  notFoundComponent: NotFound,
})
const routeTree = rootRoute.addChildren([
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/admin",
    component: lazyRouteComponent(
      () => import("@/features/admin/AdminPage"),
      "AdminPage"
    ),
  }),
  ...(["/", "/account", "/trends"] as const).map((path) =>
    createRoute({
      getParentRoute: () => rootRoute,
      path,
      component: CityApp,
      validateSearch: (
        search: Record<string, unknown>
      ): {
        place?: string
        topic?: Topic
        station?: string
        pollutant?: "pm25" | "pm10" | "no2" | "o3"
      } => ({
        topic:
          typeof search.topic === "string" &&
          Object.hasOwn(topicKeys, search.topic)
            ? (search.topic as Topic)
            : undefined,
        pollutant:
          search.pollutant === "pm25" ||
          search.pollutant === "pm10" ||
          search.pollutant === "no2" ||
          search.pollutant === "o3"
            ? search.pollutant
            : undefined,
        station:
          typeof search.station === "string" ? search.station : undefined,
        place: typeof search.place === "string" ? search.place : undefined,
      }),
    })
  ),
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/places",
    beforeLoad: ({ location }) => {
      const params = new URLSearchParams(location.searchStr)
      const place = params.get("place")
      if (place)
        throw redirect({
          to: "/",
          search: { ...location.search, place },
          replace: true,
        })
      throw redirect({ to: "/account", replace: true })
    },
  }),
  createRoute({
    getParentRoute: () => rootRoute,
    path: "/login",
    component: LoginPage,
  }),
])
export const router = createRouter({ routeTree })
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router
  }
}
