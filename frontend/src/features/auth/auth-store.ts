import type { MessageKey } from "@/i18n/messages"
import { create } from "zustand"

import {
  initializeKeycloakSession,
  loginWithKeycloak,
  logoutFromKeycloak,
} from "@/features/auth/keycloak"
import {
  fetchAuthConfig,
  type AuthConfig,
  type AuthMode,
  type SocialProvider,
} from "@/features/auth/auth-config"
import type {
  AuthStatus,
  AuthUser,
  LoginIntent,
  PlaceSaveIntent,
} from "@/features/auth/types"

type AuthState = {
  config: AuthConfig | null
  error: MessageKey | null
  initialize: () => Promise<void>
  pendingSave: PlaceSaveIntent | null
  login: (provider?: SocialProvider, intent?: LoginIntent) => Promise<void>
  logout: () => Promise<void>
  mode: AuthMode
  rejectSession: (message: MessageKey) => void
  status: AuthStatus
  token: string | null
  user: AuthUser | null
}

const demoUser: AuthUser = {
  email: "demo@droplet.local",
  name: "Droplet Demo",
  subject: "demo-user",
}

export const useAuthStore = create<AuthState>((set, get) => ({
  config: null,
  error: null,
  pendingSave: null,
  initialize: async () => {
    set({ error: null, status: "loading" })
    try {
      const config = await fetchAuthConfig()
      set({ config, mode: config.authMode })
      if (config.authMode === "demo") {
        set({ status: "authenticated", token: "demo-token", user: demoUser })
        return
      }
      const session = await initializeKeycloakSession(config)
      set({
        status: session.user ? "authenticated" : "unauthenticated",
        pendingSave: session.pendingSave,
        token: session.token,
        user: session.user,
      })
    } catch {
      set({
        error: "authFailed",
        status: "unauthenticated",
        token: null,
        user: null,
      })
    }
  },
  login: async (provider, intent) => {
    try {
      const config = get().config ?? (await fetchAuthConfig())
      set({ config, mode: config.authMode, error: null })
      if (config.authMode === "demo") {
        set({
          error: null,
          status: "authenticated",
          pendingSave: intent?.savePlace ?? null,
          token: "demo-token",
          user: demoUser,
        })
        return
      }

      await initializeKeycloakSession(config)
      await loginWithKeycloak(config, provider, intent)
    } catch {
      set({ error: "loginFailed" })
    }
  },
  logout: async () => {
    if (get().mode === "keycloak") {
      try {
        await logoutFromKeycloak()
      } catch {
        set({ error: "logoutFailed" })
        return
      }
    }

    set({ error: null, status: "unauthenticated", token: null, user: null })
  },
  mode: "keycloak",
  rejectSession: (message) => {
    set({ error: message, status: "unauthenticated", token: null, user: null })
  },
  status: "loading",
  token: null,
  user: null,
}))
