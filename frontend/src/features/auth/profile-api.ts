import { useAuthStore } from "./auth-store"
import { refreshKeycloakToken } from "./keycloak"

export const profileFields = [
  "username",
  "firstName",
  "lastName",
  "email",
] as const
export type ProfileField = (typeof profileFields)[number]
export type ProfileValues = Partial<Record<ProfileField, string>>
export type AccountDetails = ProfileValues & {
  id: string
  attributes?: Record<string, string[]>
  userProfileMetadata: {
    attributes: { name: string; required?: boolean; readOnly?: boolean }[]
  }
}

export class ProfileValidationError extends Error {
  readonly field?: ProfileField
  readonly emailTaken: boolean
  constructor(field?: ProfileField, emailTaken = false) {
    super("Profile validation failed")
    this.field = field
    this.emailTaken = emailTaken
  }
}

async function accountRequest(subject: string, init: RequestInit) {
  const { config } = useAuthStore.getState()
  if (!config) throw new Error("Authentication configuration unavailable")
  const token = await refreshKeycloakToken()
  const auth = useAuthStore.getState()
  if (auth.user?.subject !== subject) throw new Error("Account changed")
  if (!token) {
    auth.rejectSession("sessionExpired")
    throw new Error("Session expired")
  }
  const realm = encodeURIComponent(config.realm)
  const response = await fetch(
    `${config.url.replace(/\/$/, "")}/realms/${realm}/account/`,
    {
      ...init,
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: "application/json",
        ...(init.body && { "Content-Type": "application/json" }),
      },
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
    }
  )
  if (!response.ok) {
    if (response.status === 400 || response.status === 409) {
      const payload = await response.json().catch(() => ({}))
      const issue = payload.errors?.[0] ?? payload
      throw new ProfileValidationError(
        profileFields.find((field) => field === issue.field),
        issue.errorMessage === "emailExistsMessage"
      )
    }
    throw new Error(`Account request failed (${response.status})`)
  }
  return response
}

export async function readProfile(
  subject: string,
  signal?: AbortSignal
): Promise<AccountDetails> {
  const response = await accountRequest(subject, { signal })
  const profile: AccountDetails = await response.json()
  if (
    profile.id !== subject ||
    !Array.isArray(profile.userProfileMetadata?.attributes)
  )
    throw new Error("Unexpected account profile")
  return profile
}

export async function saveProfile(subject: string, changes: ProfileValues) {
  // Keycloak replaces omitted user attributes. Keep current values for fields outside this edit.
  const current = await readProfile(subject)
  const values = Object.fromEntries(
    profileFields.map((field) => [field, current[field]])
  )
  await accountRequest(subject, {
    method: "POST",
    body: JSON.stringify({
      ...values,
      ...changes,
      attributes: current.attributes,
    }),
  })
  return { ...current, ...changes }
}
