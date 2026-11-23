import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useI18n } from "@/i18n/use-i18n"
import { useAuthStore } from "./auth-store"
import {
  profileFields,
  ProfileValidationError,
  readProfile,
  saveProfile,
  type ProfileValues,
} from "./profile-api"

const autocomplete = {
  username: "username",
  firstName: "given-name",
  lastName: "family-name",
  email: "email",
}

export function AccountProfile({
  subject,
  securityUrl,
}: {
  subject: string
  securityUrl: string
}) {
  const { t } = useI18n()
  return (
    <>
      <ProfileForm subject={subject} />
      <Button asChild variant="outline" className="mt-5" size="lg">
        <a href={securityUrl} target="_blank" rel="noopener noreferrer">
          {t("securitySettings")}
        </a>
      </Button>
    </>
  )
}

function ProfileForm({ subject }: { subject: string }) {
  const { t } = useI18n()
  const client = useQueryClient()
  const [draft, setDraft] = useState<ProfileValues>({})
  const queryKey = ["account-profile", subject]
  const profile = useQuery({
    queryKey,
    queryFn: ({ signal }) => readProfile(subject, signal),
    gcTime: 0,
    staleTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
  })
  const save = useMutation({
    mutationFn: (changes: ProfileValues) => saveProfile(subject, changes),
    retry: false,
    onSuccess: (saved) => {
      const { user } = useAuthStore.getState()
      if (user?.subject !== subject) return
      client.setQueryData(queryKey, saved)
      setDraft({})
      useAuthStore.setState({
        user: {
          ...user,
          email: saved.email,
          name:
            [saved.firstName, saved.lastName].filter(Boolean).join(" ") ||
            saved.username ||
            user.name,
        },
      })
      void client.invalidateQueries({ queryKey })
    },
  })
  const details = profile.data
  if (!details) {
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
  }

  const changes: ProfileValues = {}
  for (const field of profileFields) {
    if (draft[field] !== undefined && draft[field] !== (details[field] ?? ""))
      changes[field] = draft[field]
  }
  const error =
    save.error instanceof ProfileValidationError ? save.error : undefined
  return (
    <form
      aria-labelledby="profile-title"
      onSubmit={(event) => {
        event.preventDefault()
        if (!save.isPending && Object.keys(changes).length) save.mutate(changes)
      }}
    >
      <h2 id="profile-title">{t("profileDetails")}</h2>
      <fieldset disabled={save.isPending} className="grid gap-4 sm:grid-cols-2">
        {profileFields.map((field) => {
          const metadata = details.userProfileMetadata.attributes.find(
            (attr) => attr.name === field
          )
          if (!metadata) return null
          return (
            <label
              key={field}
              className={
                field === "email" || field === "username" ? "sm:col-span-2" : ""
              }
            >
              <span className="mb-1 block text-sm font-medium">{t(field)}</span>
              <Input
                name={field}
                autoComplete={autocomplete[field]}
                type={field === "email" ? "email" : "text"}
                value={draft[field] ?? details[field] ?? ""}
                required={metadata.required}
                readOnly={metadata.readOnly}
                aria-invalid={error?.field === field || undefined}
                aria-describedby={
                  error?.field === field ? "profile-error" : undefined
                }
                className="h-10 read-only:bg-muted read-only:text-muted-foreground"
                onChange={(event) => {
                  setDraft({ ...draft, [field]: event.currentTarget.value })
                  save.reset()
                }}
              />
            </label>
          )
        })}
      </fieldset>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <Button
          type="submit"
          size="lg"
          disabled={save.isPending || !Object.keys(changes).length}
        >
          {t(save.isPending ? "profileSaving" : "profileSave")}
        </Button>
        <span role="status" className="text-sm">
          {save.isSuccess && t("profileSaved")}
        </span>
      </div>
      {save.isError && (
        <p
          id="profile-error"
          role="alert"
          className="mt-2 text-sm text-destructive"
        >
          {error?.emailTaken
            ? t("profileEmailTaken")
            : error?.field
              ? t("profileFieldInvalid", { field: t(error.field) })
              : t("profileSaveFailed")}
        </p>
      )}
    </form>
  )
}
