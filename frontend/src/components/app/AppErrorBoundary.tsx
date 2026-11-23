import { Alert01Icon, RefreshIcon } from "@hugeicons/core-free-icons"
import { Component, type ErrorInfo, type ReactNode } from "react"
import { ProductIcon } from "@/components/app/ProductIcon"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import { DisplayPreferences } from "@/i18n/DisplayPreferences"

export function ErrorScreen() {
  const { t } = useI18n()
  return (
    <main className="flex min-h-svh bg-muted/40 p-4 text-foreground">
      <section className="m-auto w-full max-w-md rounded-md border bg-card p-5 shadow-sm">
        <DisplayPreferences />
        <div className="my-4 flex items-start gap-3" role="alert">
          <ProductIcon icon={Alert01Icon} />
          <div className="min-w-0">
            <h1 className="font-semibold">{t("workspaceUnavailable")}</h1>
            <p className="mt-1 text-sm leading-6 text-muted-foreground">
              {t("interfaceError")}
            </p>
          </div>
        </div>
        <Button className="w-full" onClick={() => window.location.reload()}>
          <ProductIcon icon={RefreshIcon} />
          {t("reloadWorkspace")}
        </Button>
      </section>
    </main>
  )
}

export class AppErrorBoundary extends Component<
  { children: ReactNode },
  { error: Error | null }
> {
  state: { error: Error | null } = { error: null }
  static getDerivedStateFromError(error: Error) {
    return { error }
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Droplet UI boundary caught an error", error, info)
  }
  render() {
    return this.state.error ? <ErrorScreen /> : this.props.children
  }
}
