export type AuthStatus = "loading" | "authenticated" | "unauthenticated"

export type AuthUser = {
  email?: string
  name: string
  subject: string
}

export type PlaceSaveIntent = { id: string; isDefault?: boolean }

export type LoginIntent = {
  savePlace?: PlaceSaveIntent
  destination?: "/account"
}
