import { ErrorScreen } from "@/components/app/AppErrorBoundary"
import { NotFound } from "@/routes/NotFound"
import {
  createRootRoute,
  createRoute,
  createRouter,
} from "@tanstack/react-router"
import { CityApp } from "@/components/app/CityApp"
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
      ): { place?: string } => ({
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
