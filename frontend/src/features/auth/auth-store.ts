import type { MessageKey } from "@/i18n/messages"
import { create } from "zustand"

import {
  initializeKeycloakSession,
  loginWithKeycloak,
  logoutFromKeycloak,
} from "@/features/auth/keycloak"
import {
  fallbackAuthConfig,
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
  config: AuthConfig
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
  config: fallbackAuthConfig,
  error: null,
  pendingSave: null,
  initialize: async () => {
    set({ error: null, status: "loading" })
    const config = await resolveAuthConfig()
    set({ config, mode: config.authMode })

    if (config.authMode === "demo") {
      set({ status: "authenticated", token: "demo-token", user: demoUser })
      return
    }

    try {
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
    const config = get().config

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

    try {
      set({ error: null })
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
  mode: fallbackAuthConfig.authMode,
  rejectSession: (message) => {
    set({ error: message, status: "unauthenticated", token: null, user: null })
  },
  status: "loading",
  token: null,
  user: null,
}))

async function resolveAuthConfig() {
  try {
    return await fetchAuthConfig()
  } catch {
    return fallbackAuthConfig
  }
}
