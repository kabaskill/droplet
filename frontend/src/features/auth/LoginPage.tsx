import { useI18n } from "@/i18n/use-i18n"
import { DisplayPreferences } from "@/i18n/DisplayPreferences"
import { Navigate } from "@tanstack/react-router"
import { DropletIcon, SparklesIcon } from "@hugeicons/core-free-icons"

import { ProductIcon } from "@/components/app/ProductIcon"
import { SignInOptions } from "./SignInOptions"
import { useAuthStore } from "@/features/auth/auth-store"

export function LoginPage() {
  const { t } = useI18n()
  const mode = useAuthStore((state) => state.mode)
  const status = useAuthStore((state) => state.status)

  if (
    status === "authenticated" &&
    !new URLSearchParams(window.location.search).has("token")
  ) {
    return <Navigate to="/" />
  }

  return (
    <main className="flex min-h-svh bg-[linear-gradient(180deg,oklch(0.985_0.002_197.1),oklch(0.953_0.01_165.6))] p-4 text-foreground dark:bg-background dark:bg-none">
      <section className="mx-auto flex w-full max-w-md flex-col justify-center gap-6">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-md bg-primary text-primary-foreground shadow-sm">
            <ProductIcon icon={DropletIcon} size={22} />
          </span>
          <div>
            <h1 className="text-xl font-semibold tracking-normal">Droplet</h1>
          </div>
        </div>

        <DisplayPreferences />
        <div className="rounded-md border bg-card p-5 shadow-sm">
          <div className="mb-5 flex items-start gap-3">
            <span className="mt-0.5 flex size-8 items-center justify-center rounded-md bg-accent text-primary">
              <ProductIcon icon={SparklesIcon} />
            </span>
            <div className="min-w-0">
              <h2 className="font-medium">{t("signIn")}</h2>
              <p className="mt-1 text-sm leading-6 text-muted-foreground">
                {mode === "demo" ? t("demoLogin") : t("loginDescription")}
              </p>
            </div>
          </div>

          <SignInOptions />
        </div>
      </section>
    </main>
  )
}
