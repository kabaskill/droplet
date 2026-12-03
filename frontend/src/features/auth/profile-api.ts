import { authClient } from "./auth-client"

export async function readProfile(subject: string) {
  const { data, error } = await authClient.getSession({
    query: { disableCookieCache: true },
  })
  if (error || data?.user.id !== subject)
    throw new Error("Account session changed")
  return data.user
}

export async function saveProfile(subject: string, name: string) {
  await readProfile(subject)
  const { error } = await authClient.updateUser({ name })
  if (error) throw new Error("Profile update failed")
  return readProfile(subject)
}
