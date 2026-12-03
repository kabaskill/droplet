import { useEffect, useId, useRef, useState, type RefObject } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useI18n } from "@/i18n/use-i18n"
import { useAuthStore } from "./auth-store"
import { authClient } from "./auth-client"
import { PasswordInput } from "./PasswordInput"
import type { MessageKey } from "@/i18n/messages"
import type { LoginIntent } from "./types"

type Screen = "login" | "register" | "forgot" | "reset"
export function SignInOptions({ intent }: { intent?: LoginIntent }) {
  const { t } = useI18n()
  const { login, mode, status, config } = useAuthStore()
  const id = useId()
  const [token, setToken] = useState(() =>
    new URLSearchParams(window.location.search).get("token")
  )
  const [screen, setScreen] = useState<Screen>(token ? "reset" : "login")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<MessageKey | null>(null)
  const [notice, setNotice] = useState<MessageKey | null>(null)
  const errorRef = useRef<HTMLParagraphElement>(null)
  const submitLabel =
    screen === "register"
      ? "createAccount"
      : screen === "forgot"
        ? "sendResetLink"
        : screen === "reset"
          ? "resetPassword"
          : "signIn"
  useEffect(() => {
    if (error) errorRef.current?.focus()
  }, [error])
  function changeScreen(next: Screen) {
    setScreen(next)
    setError(null)
    setNotice(null)
  }
  async function submit(form: HTMLFormElement) {
    if (busy) return
    const data = new FormData(form)
    const email = String(data.get("email") ?? "")
    const password = String(data.get("password") ?? "")
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      if (mode === "demo") {
        await login(intent)
        return
      }
      if (screen === "forgot") {
        const result = await authClient.requestPasswordReset({
          email,
          redirectTo: window.location.origin + "/login",
        })
        if (result.error) throw new Error()
        setNotice("resetLinkSent")
      } else if (screen === "reset") {
        if (!token) throw new Error()
        const result = await authClient.resetPassword({
          newPassword: password,
          token,
        })
        if (result.error) throw new Error()
        setToken(null)
        window.history.replaceState(null, "", "/login")
        setScreen("login")
        setNotice("passwordReset")
        form.reset()
      } else {
        const result =
          screen === "register"
            ? await authClient.signUp.email({
                email,
                password,
                name: String(data.get("name")),
                callbackURL: window.location.origin + "/account",
              })
            : await authClient.signIn.email({ email, password })
        if (result.error) {
          setError(
            result.error.code === "USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL" ||
              result.error.code === "USER_ALREADY_EXISTS"
              ? "profileEmailTaken"
              : "credentialsFailed"
          )
          return
        }
        const dialog = form.closest("dialog")
        await login(dialog && !dialog.open ? undefined : intent)
        form.reset()
      }
    } catch {
      setError(screen === "forgot" ? "resetFailed" : "credentialsFailed")
    } finally {
      setBusy(false)
    }
  }
  return (
    <form
      method="post"
      action="/auth/sign-in/email"
      aria-labelledby={id + "-title"}
      className="grid gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        void submit(event.currentTarget)
      }}
      onInput={() => setError(null)}
    >
      <h3 id={id + "-title"} className="font-medium">
        {t(submitLabel)}
      </h3>
      {mode !== "demo" && (
        <>
          {screen === "register" && (
            <div>
              <label htmlFor={id + "-name"} className="mb-1 block text-sm">
                {t("displayName")} *
              </label>
              <Input
                id={id + "-name"}
                name="name"
                autoComplete="name"
                required
                maxLength={100}
                className="min-h-12 text-base md:text-base"
              />
            </div>
          )}
          {screen !== "reset" && (
            <div>
              <label htmlFor={id + "-email"} className="mb-1 block text-sm">
                {t("email")} *
              </label>
              <Input
                id={id + "-email"}
                name="email"
                type="email"
                autoComplete="username"
                spellCheck={false}
                autoCapitalize="none"
                autoCorrect="off"
                required
                maxLength={254}
                className="min-h-12 text-base md:text-base"
              />
            </div>
          )}
          {screen !== "forgot" && (
            <div>
              <label htmlFor={id + "-password"} className="mb-1 block text-sm">
                {t("password")} *
              </label>
              <PasswordInput
                id={id + "-password"}
                name="password"
                required
                minLength={screen === "login" ? 1 : 12}
                maxLength={128}
                autoComplete={
                  screen === "login" ? "current-password" : "new-password"
                }
                enterKeyHint="done"
                aria-describedby={screen === "login" ? undefined : id + "-hint"}
              />
              {screen !== "login" && (
                <p
                  id={id + "-hint"}
                  className="mt-1 text-sm text-muted-foreground"
                >
                  {t("passwordHint")}
                </p>
              )}
            </div>
          )}
        </>
      )}
      {error && (
        <p
          ref={errorRef}
          tabIndex={-1}
          role="alert"
          className="text-sm text-destructive"
        >
          {t(error)}
        </p>
      )}
      {notice && (
        <p role="status" className="text-sm">
          {t(notice)}
        </p>
      )}
      <Button
        type="submit"
        size="lg"
        className="min-h-12"
        disabled={busy || status === "loading"}
      >
        {t(busy ? "authWorking" : submitLabel)}
      </Button>
      {mode !== "demo" && (
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="link"
            className="min-h-12"
            disabled={busy}
            onClick={() =>
              changeScreen(screen === "login" ? "register" : "login")
            }
          >
            {t(screen === "login" ? "createAccount" : "backToSignIn")}
          </Button>
          {screen === "login" && config?.emailEnabled && (
            <Button
              type="button"
              variant="link"
              className="min-h-12"
              disabled={busy}
              onClick={() => changeScreen("forgot")}
            >
              {t("forgotPassword")}
            </Button>
          )}
        </div>
      )}
    </form>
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
      onClose={() => dialog.current?.querySelector("form")?.reset()}
      aria-labelledby="signin-title"
      aria-describedby="signin-description"
      className="fixed inset-0 m-auto max-h-[90svh] w-[min(28rem,calc(100%-2rem))] max-w-full overflow-y-auto rounded-xl border bg-card p-6 text-card-foreground shadow-xl backdrop:bg-black/50"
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
        <Button variant="ghost" type="submit" className="min-h-12">
          {t("keepExploring")}
        </Button>
      </form>
    </dialog>
  )
}
