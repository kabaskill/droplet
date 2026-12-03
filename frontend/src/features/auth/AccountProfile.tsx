import { useId, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useI18n } from "@/i18n/use-i18n"
import { useAuthStore } from "./auth-store"
import { authClient, clearAccessToken } from "./auth-client"
import { readProfile, saveProfile } from "./profile-api"
import { AccountSecurity } from "./AccountSecurity"

export function AccountProfile({ subject }: { subject: string }) {
  const { t } = useI18n()
  const id = useId()
  const client = useQueryClient()
  const [draft, setDraft] = useState<string | null>(null)
  const [emailNotice, setEmailNotice] = useState(false)
  const queryKey = ["account-profile", subject]
  const emailEnabled = useAuthStore((state) => state.config?.emailEnabled)
  const profile = useQuery({
    queryKey,
    queryFn: () => readProfile(subject),
    gcTime: 0,
    staleTime: 0,
    retry: false,
  })
  const save = useMutation({
    mutationFn: (name: string) => saveProfile(subject, name),
    retry: false,
    onSuccess: (saved) => {
      const { user } = useAuthStore.getState()
      if (user?.subject !== subject) return
      clearAccessToken()
      client.setQueryData(queryKey, saved)
      setDraft(null)
      useAuthStore.setState({
        user: { ...user, name: saved.name, email: saved.email },
      })
    },
  })
  const changeEmail = useMutation({
    mutationFn: async (newEmail: string) => {
      await readProfile(subject)
      const { error } = await authClient.changeEmail({
        newEmail,
        callbackURL: window.location.origin + "/account",
      })
      if (error) throw new Error("Email change failed")
    },
    onSuccess: () => setEmailNotice(true),
  })
  const details = profile.data
  if (!details)
    return profile.isError ? (
      <div role="alert">
        {t("accountFailed")}{" "}
        <Button variant="link" onClick={() => void profile.refetch()}>
          {t("retry")}
        </Button>
      </div>
    ) : (
      <p role="status">{t("profileLoading")}</p>
    )
  return (
    <div className="grid gap-8">
      <form
        method="post"
        action="/auth/update-user"
        aria-labelledby={id + "-profile"}
        onSubmit={(event) => {
          event.preventDefault()
          save.mutate(draft ?? details.name)
        }}
      >
        <h2 id={id + "-profile"}>{t("profileDetails")}</h2>
        <label htmlFor={id + "-name"} className="mb-1 block text-sm">
          {t("displayName")} *
        </label>
        <Input
          id={id + "-name"}
          name="name"
          autoComplete="name"
          value={draft ?? details.name}
          required
          maxLength={100}
          className="min-h-12 text-base md:text-base"
          onChange={(event) => {
            setDraft(event.currentTarget.value)
            save.reset()
          }}
        />
        <p className="mt-3 text-sm">{details.email}</p>
        <Button
          type="submit"
          size="lg"
          className="mt-4 min-h-12"
          disabled={save.isPending}
        >
          {t(save.isPending ? "profileSaving" : "profileSave")}
        </Button>
        {save.isSuccess && (
          <p role="status" className="mt-2 text-sm">
            {t("profileSaved")}
          </p>
        )}
        {save.isError && (
          <p role="alert" className="mt-2 text-sm text-destructive">
            {t("profileSaveFailed")}
          </p>
        )}
      </form>
      {emailEnabled && (
        <form
          method="post"
          action="/auth/change-email"
          aria-labelledby={id + "-email-title"}
          onSubmit={(event) => {
            event.preventDefault()
            changeEmail.mutate(
              String(new FormData(event.currentTarget).get("newEmail"))
            )
          }}
        >
          <h2 id={id + "-email-title"}>{t("changeEmail")}</h2>
          <label htmlFor={id + "-email"} className="mb-1 block text-sm">
            {t("email")} *
          </label>
          <Input
            id={id + "-email"}
            name="newEmail"
            type="email"
            autoComplete="email"
            required
            spellCheck={false}
            className="min-h-12 text-base md:text-base"
            onChange={() => {
              changeEmail.reset()
              setEmailNotice(false)
            }}
          />
          <Button
            type="submit"
            className="mt-4 min-h-12"
            disabled={changeEmail.isPending}
          >
            {t("changeEmail")}
          </Button>
          {emailNotice && (
            <p role="status" className="mt-2 text-sm">
              {t("emailChangeSent")}
            </p>
          )}
          {changeEmail.isError && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              {t("profileSaveFailed")}
            </p>
          )}
        </form>
      )}
      <AccountSecurity subject={subject} />
    </div>
  )
}
