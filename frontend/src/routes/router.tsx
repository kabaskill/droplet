import { ErrorScreen } from "@/components/app/AppErrorBoundary"
import { NotFound } from "@/routes/NotFound"
import {
  createRootRoute,
  createRoute,
  createRouter,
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
  ...(["/", "/places", "/account"] as const).map((path) =>
    createRoute({
      getParentRoute: () => rootRoute,
      path,
      component: CityApp,
      validateSearch: (
        search: Record<string, unknown>
      ): { place?: string; topic?: Topic } => ({
        topic:
          typeof search.topic === "string" &&
          Object.hasOwn(topicKeys, search.topic)
            ? (search.topic as Topic)
            : undefined,
        place: typeof search.place === "string" ? search.place : undefined,
      }),
    })
  ),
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
