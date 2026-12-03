import { useEffect, type ReactNode } from "react"

import { authClient, clearAccessToken } from "./auth-client"
import { useAuthStore } from "@/features/auth/auth-store"

type AuthProviderProps = {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const initialize = useAuthStore((state) => state.initialize)

  useEffect(() => {
    void initialize()
  }, [initialize])

  const mode = useAuthStore((state) => state.mode)
  const status = useAuthStore((state) => state.status)
  return (
    <>
      {mode === "better-auth" && status !== "loading" && <SessionSync />}
      {children}
    </>
  )
}

function SessionSync() {
  const session = authClient.useSession()
  useEffect(() => {
    if (session.isPending || session.error) return
    const state = useAuthStore.getState()
    const user = session.data?.user
    if (
      user?.id === state.user?.subject &&
      user?.role === state.user?.role &&
      user?.name === state.user?.name &&
      user?.email === state.user?.email
    )
      return
    clearAccessToken()
    if (!user) {
      useAuthStore.setState({
        user: null,
        token: null,
        status: "unauthenticated",
        pendingSave: null,
      })
    } else {
      useAuthStore.setState({
        user: {
          subject: user.id,
          name: user.name,
          email: user.email,
          role: user.role ?? "user",
        },
        token: null,
        status: "authenticated",
        pendingSave: user.id === state.user?.subject ? state.pendingSave : null,
        error: null,
      })
    }
  }, [session.data, session.error, session.isPending])
  return null
}
