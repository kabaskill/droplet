import { useId, useState } from "react"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"
import { authClient, clearAccessToken } from "./auth-client"
import { PasswordInput } from "./PasswordInput"
import { readProfile } from "./profile-api"

export function AccountSecurity({ subject }: { subject: string }) {
  const { t } = useI18n()
  const id = useId()
  const [status, setStatus] = useState<"idle" | "busy" | "saved" | "error">(
    "idle"
  )
  async function submit(form: HTMLFormElement) {
    if (status === "busy") return
    setStatus("busy")
    const data = new FormData(form)
    try {
      await readProfile(subject)
      const { error } = await authClient.changePassword({
        currentPassword: String(data.get("currentPassword")),
        newPassword: String(data.get("newPassword")),
        revokeOtherSessions: true,
      })
      if (error) throw new Error()
      clearAccessToken()
      form.reset()
      setStatus("saved")
    } catch {
      setStatus("error")
    }
  }
  return (
    <form
      method="post"
      action="/auth/change-password"
      aria-labelledby={id + "-title"}
      className="grid gap-3"
      onSubmit={(event) => {
        event.preventDefault()
        void submit(event.currentTarget)
      }}
    >
      <h2 id={id + "-title"}>{t("changePassword")}</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor={id + "-current"} className="mb-1 block text-sm">
            {t("currentPassword")} *
          </label>
          <PasswordInput
            compact
            id={id + "-current"}
            name="currentPassword"
            autoComplete="current-password"
            required
            maxLength={128}
          />
        </div>
        <div>
          <label htmlFor={id + "-new"} className="mb-1 block text-sm">
            {t("newPassword")} *
          </label>
          <PasswordInput
            compact
            id={id + "-new"}
            name="newPassword"
            autoComplete="new-password"
            required
            minLength={12}
            maxLength={128}
          />
        </div>
      </div>
      <Button
        type="submit"
        className="h-9 justify-self-start px-3 [@media(pointer:coarse)]:min-h-12"
        disabled={status === "busy"}
      >
        {t("changePassword")}
      </Button>
      {status === "saved" && (
        <p role="status" className="text-sm">
          {t("passwordChanged")}
        </p>
      )}
      {status === "error" && (
        <p role="alert" className="text-sm text-destructive">
          {t("passwordChangeFailed")}
        </p>
      )}
    </form>
  )
}
