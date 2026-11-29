import { useState, type RefObject } from "react"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import { useAuthStore } from "./auth-store"

import type { LoginIntent } from "./types"

export function SignInOptions({ intent }: { intent?: LoginIntent }) {
  const { t } = useI18n()
  const { login, mode, status, error } = useAuthStore()
  const [busy, setBusy] = useState(false)
  async function choose() {
    setBusy(true)
    try {
      await login(intent)
    } finally {
      setBusy(false)
    }
  }
  const disabled = busy || status === "loading"
  return (
    <div className="grid gap-2">
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {t(error)}
        </p>
      )}
      <Button
        size="lg"
        className="h-10"
        disabled={disabled}
        onClick={() => void choose()}
      >
        {t(mode === "demo" ? "signIn" : "emailSignIn")}
      </Button>
    </div>
  )
}

export function SignInDialog({
  dialog,
  intent,
}: {
  dialog: RefObject<HTMLDialogElement | null>
  intent: LoginIntent
}) {
  const { t } = useI18n()
  return (
    <dialog
      ref={dialog}
      aria-labelledby="signin-title"
      aria-describedby="signin-description"
      className="fixed inset-0 m-auto w-[min(24rem,calc(100%-2rem))] max-w-full rounded-xl border bg-card p-6 text-card-foreground shadow-xl backdrop:bg-black/50"
    >
      <h2 id="signin-title" className="text-xl font-semibold">
        {t(intent.savePlace ? "signInSave" : "signIn")}
      </h2>
      <p
        id="signin-description"
        className="mt-2 mb-5 text-sm text-muted-foreground"
      >
        {t("signInExplanation")}
      </p>
      <SignInOptions intent={intent} />
      <form method="dialog" className="mt-3 text-center">
        <Button variant="ghost" type="submit">
          {t("keepExploring")}
        </Button>
      </form>
    </dialog>
  )
}
