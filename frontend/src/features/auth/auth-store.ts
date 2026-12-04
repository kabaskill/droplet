import { create } from "zustand"
import type { MessageKey } from "@/i18n/messages"
import {
  readSession,
  signedInSession,
  signOut,
  clearAccessToken,
} from "./auth-client"
import { fetchAuthConfig, type AuthConfig, type AuthMode } from "./auth-config"
import type {
  AuthStatus,
  AuthUser,
  LoginIntent,
  PlaceSaveIntent,
} from "./types"

type AuthState = {
  config: AuthConfig | null
  error: MessageKey | null
  initialize: () => Promise<void>
  pendingSave: PlaceSaveIntent | null
  login: (intent?: LoginIntent) => Promise<void>
  logout: () => Promise<void>
  mode: AuthMode
  rejectSession: (message: MessageKey) => void
  status: AuthStatus
  token: string | null
  user: AuthUser | null
}
const demoUser = {
  email: "demo@droplet.local",
  name: "Droplet Demo",
  subject: "demo-user",
}
let initialization: Promise<void> | null = null

export const useAuthStore = create<AuthState>((set, get) => ({
  config: null,
  error: null,
  pendingSave: null,
  mode: "better-auth",
  status: "loading",
  token: null,
  user: null,
  initialize: () => {
    initialization ??= (async () => {
      try {
        const config = await fetchAuthConfig()
        set({ config, mode: config.authMode })
        if (config.authMode === "demo") {
          set({ status: "authenticated", token: "demo-token", user: demoUser })
          return
        }
        const session = await readSession()
        set({
          ...session,
          status: session.user ? "authenticated" : "unauthenticated",
          error: null,
        })
      } catch {
        set({
          status: "unauthenticated",
          error: "authFailed",
          token: null,
          user: null,
        })
        initialization = null
      }
    })()
    return initialization
  },
  // Called after Better Auth verifies credentials, or directly in demo mode.
  login: async (intent) => {
    if (get().mode === "demo") {
      set({
        status: "authenticated",
        token: "demo-token",
        user: demoUser,
        pendingSave: intent?.savePlace ?? null,
        error: null,
      })
    } else {
      const session = await signedInSession(intent)
      set({ ...session, status: "authenticated", error: null })
    }
  },
  logout: async () => {
    try {
      if (get().mode === "better-auth") await signOut()
      set({
        status: "unauthenticated",
        token: null,
        user: null,
        pendingSave: null,
        error: null,
      })
    } catch {
      set({ error: "logoutFailed" })
    }
  },
  rejectSession: (error) => {
    clearAccessToken()
    set({
      error,
      status: "unauthenticated",
      token: null,
      user: null,
      pendingSave: null,
    })
  },
}))
