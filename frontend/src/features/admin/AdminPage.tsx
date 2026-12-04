import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { authClient } from "@/features/auth/auth-client"
import { useAuthStore } from "@/features/auth/auth-store"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useI18n } from "@/i18n/use-i18n"

type ChangeKind = "ban" | "unban" | "role" | "revokeAll"
type Action =
  | {
      [K in ChangeKind]: { kind: K; id: string; role?: "admin" | "user" }
    }[ChangeKind]
  | { kind: "revoke"; token: string }

type Audit = {
  id: string
  actor_id: string
  action: string
  target_id: string | null
  outcome: string
  created_at: string
}

export function AdminPage() {
  const { t, time } = useI18n()
  const auth = useAuthStore()
  const allowed =
    auth.status === "authenticated" &&
    !!auth.user?.role?.split(",").includes("admin")
  const client = useQueryClient()
  const [draft, setDraft] = useState("")
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const rootKey = ["admin", auth.user?.subject]
  const users = useQuery({
    queryKey: [...rootKey, "users", search, page],
    enabled: allowed,
    gcTime: 0,
    retry: false,
    queryFn: async () => {
      const { data, error } = await authClient.admin.listUsers({
        query: {
          limit: 20,
          offset: page * 20,
          searchValue: search || undefined,
          searchField: "email",
          searchOperator: "contains",
          sortBy: "createdAt",
          sortDirection: "desc",
        },
      })
      if (error) throw new Error("User list unavailable")
      return data
    },
  })
  const sessions = useQuery({
    queryKey: [...rootKey, "sessions", selected],
    enabled: allowed && !!selected,
    gcTime: 0,
    retry: false,
    queryFn: async () => {
      const { data, error } = await authClient.admin.listUserSessions({
        userId: selected!,
      })
      if (error) throw new Error("Sessions unavailable")
      return data.sessions
    },
  })
  const audit = useQuery({
    queryKey: [...rootKey, "audit"],
    enabled: allowed,
    gcTime: 0,
    retry: false,
    queryFn: async (): Promise<Audit[]> => {
      const response = await fetch("/auth/admin/audit", { cache: "no-store" })
      if (!response.ok) throw new Error("Audit unavailable")
      return response.json()
    },
  })
  const action = useMutation({
    mutationFn: async (change: Action) => {
      const result =
        change.kind === "ban"
          ? await authClient.admin.banUser({ userId: change.id })
          : change.kind === "unban"
            ? await authClient.admin.unbanUser({ userId: change.id })
            : change.kind === "role"
              ? await authClient.admin.setRole({
                  userId: change.id,
                  role: change.role!,
                })
              : change.kind === "revokeAll"
                ? await authClient.admin.revokeUserSessions({
                    userId: change.id,
                  })
                : await authClient.admin.revokeUserSession({
                    sessionToken: change.token,
                  })
      if (result.error) throw new Error("Administrative action failed")
    },
    onSettled: () => {
      void client.invalidateQueries({ queryKey: rootKey })
    },
  })
  const person = users.data?.users.find((user) => user.id === selected)
  const own = selected === auth.user?.subject
  const date = (value: string | Date) => time(new Date(value).toISOString())
  function confirm(change: Action) {
    if (window.confirm(t("adminConfirm"))) action.mutate(change)
  }
  return (
    <main className="mx-auto min-h-svh max-w-6xl p-4 text-foreground sm:p-8">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-semibold">{t("admin")}</h1>
        <Button asChild variant="outline">
          <Link to="/">{t("trendsBackToMap")}</Link>
        </Button>
      </header>
      {!allowed ? (
        <p role="status">
          {t(auth.status === "loading" ? "authWorking" : "adminRequired")}
        </p>
      ) : (
        <div className="grid gap-8">
          <section aria-labelledby="admin-users">
            <h2 id="admin-users" className="mb-4 text-xl font-medium">
              {t("adminUsers")}
            </h2>
            <form
              method="get"
              action="/admin"
              className="mb-4 flex flex-wrap items-end gap-3"
              onSubmit={(event) => {
                event.preventDefault()
                setSearch(draft.trim())
                setPage(0)
                setSelected(null)
              }}
            >
              <label className="grid gap-1 text-sm" htmlFor="admin-search">
                {t("adminSearch")}
                <Input
                  id="admin-search"
                  name="q"
                  type="search"
                  value={draft}
                  onChange={(event) => setDraft(event.currentTarget.value)}
                  className="min-h-11 w-72 max-w-full"
                />
              </label>
              <Button type="submit" className="min-h-11">
                {t("adminSearchButton")}
              </Button>
            </form>
            {users.isPending && <p role="status">{t("authWorking")}</p>}
            {users.isError && (
              <p role="alert">
                {t("adminLoadFailed")}{" "}
                <Button variant="link" onClick={() => void users.refetch()}>
                  {t("retry")}
                </Button>
              </p>
            )}
            {users.data && (
              <>
                <div
                  role="region"
                  aria-labelledby="admin-users"
                  tabIndex={0}
                  className="max-h-[32rem] overflow-auto rounded-lg border"
                >
                  <table className="w-full border-separate border-spacing-0 text-left text-sm">
                    <caption className="sr-only">{t("adminUsers")}</caption>
                    <thead className="sticky top-0 z-10 bg-card">
                      <tr>
                        {[
                          "email",
                          "displayName",
                          "adminRole",
                          "adminStatus",
                          "adminCreated",
                        ].map((key) => (
                          <th
                            key={key}
                            scope="col"
                            className="border-b p-3 font-medium whitespace-nowrap"
                          >
                            {t(
                              key as
                                | "email"
                                | "displayName"
                                | "adminRole"
                                | "adminStatus"
                                | "adminCreated"
                            )}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {users.data.users.map((user) => (
                        <tr
                          key={user.id}
                          className={
                            selected === user.id ? "bg-primary/10" : ""
                          }
                        >
                          <th
                            scope="row"
                            className="sticky left-0 border-b bg-card p-3 text-left font-normal"
                          >
                            <button
                              type="button"
                              className="min-h-10 text-left text-primary underline-offset-4 hover:underline"
                              onClick={() => {
                                setSelected(user.id)
                                action.reset()
                              }}
                            >
                              {user.email}
                            </button>
                          </th>
                          <td className="border-b p-3 whitespace-nowrap">
                            {user.name}
                          </td>
                          <td className="border-b p-3">
                            {user.role === "admin"
                              ? t("adminAdministrator")
                              : t("adminMember")}
                          </td>
                          <td className="border-b p-3 whitespace-nowrap">
                            {t(
                              user.banned
                                ? "adminDisabled"
                                : user.emailVerified
                                  ? "adminVerified"
                                  : "adminUnverified"
                            )}
                          </td>
                          <td className="border-b p-3 whitespace-nowrap">
                            {date(user.createdAt)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!users.data.users.length && (
                    <p className="p-4">{t("adminNoUsers")}</p>
                  )}
                </div>
                <nav
                  aria-label={t("adminPages")}
                  className="mt-3 flex items-center gap-3"
                >
                  <Button
                    variant="outline"
                    disabled={page === 0}
                    onClick={() => {
                      setPage(page - 1)
                      setSelected(null)
                    }}
                  >
                    {t("adminPrevious")}
                  </Button>
                  <span className="text-sm" role="status">
                    {page + 1} · {users.data.total} {t("adminUsers")}
                  </span>
                  <Button
                    variant="outline"
                    disabled={(page + 1) * 20 >= users.data.total}
                    onClick={() => {
                      setPage(page + 1)
                      setSelected(null)
                    }}
                  >
                    {t("adminNext")}
                  </Button>
                </nav>
              </>
            )}
          </section>
          {person && (
            <section
              aria-labelledby="admin-person"
              className="rounded-lg border bg-card p-5"
            >
              <h2 id="admin-person" className="text-lg font-medium">
                {person.name}
              </h2>
              <p className="mt-1 text-sm break-all text-muted-foreground">
                {person.email}
              </p>
              <div className="my-4 flex flex-wrap gap-3">
                <Button
                  variant="outline"
                  disabled={own || action.isPending}
                  onClick={() =>
                    confirm({
                      kind: person.banned ? "unban" : "ban",
                      id: person.id,
                    })
                  }
                >
                  {t(person.banned ? "adminEnable" : "adminDisable")}
                </Button>
                <Button
                  variant="outline"
                  disabled={own || action.isPending}
                  onClick={() =>
                    confirm({
                      kind: "role",
                      id: person.id,
                      role: person.role === "admin" ? "user" : "admin",
                    })
                  }
                >
                  {t(person.role === "admin" ? "adminDemote" : "adminPromote")}
                </Button>
                <Button
                  variant="outline"
                  disabled={own || action.isPending}
                  onClick={() => confirm({ kind: "revokeAll", id: person.id })}
                >
                  {t("adminRevokeAll")}
                </Button>
              </div>
              {action.isError && (
                <p role="alert" className="text-sm text-destructive">
                  {t("adminActionFailed")}
                </p>
              )}
              {action.isSuccess && (
                <p role="status" className="text-sm">
                  {t("adminActionSaved")}
                </p>
              )}
              <h3 className="my-3 font-medium">{t("adminSessions")}</h3>
              {sessions.isPending && <p role="status">{t("authWorking")}</p>}
              {sessions.isError && <p role="alert">{t("adminLoadFailed")}</p>}
              {!sessions.isPending && !sessions.data?.length && (
                <p className="text-sm">{t("adminNoSessions")}</p>
              )}
              <ul className="divide-y">
                {sessions.data?.map((session) => (
                  <li
                    key={session.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
                  >
                    <span>
                      {t("adminCreated")}: {date(session.createdAt)} ·{" "}
                      {t("adminExpires")}: {date(session.expiresAt)}
                    </span>
                    <Button
                      variant="outline"
                      disabled={own || action.isPending}
                      onClick={() =>
                        confirm({ kind: "revoke", token: session.token })
                      }
                    >
                      {t("adminRevoke")}
                    </Button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section aria-labelledby="admin-audit">
            <h2 id="admin-audit" className="mb-3 text-xl font-medium">
              {t("adminAudit")}
            </h2>
            {audit.isError && <p role="alert">{t("adminLoadFailed")}</p>}
            <ul className="divide-y rounded-lg border px-4">
              {audit.data?.map((entry) => (
                <li key={entry.id} className="py-3 text-sm">
                  <p>
                    {entry.action} · {entry.outcome} · {date(entry.created_at)}
                  </p>
                  <p className="mt-1 text-xs break-all text-muted-foreground">
                    {t("adminActor")}: {entry.actor_id} · {t("adminTarget")}:{" "}
                    {entry.target_id ?? "—"}
                  </p>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </main>
  )
}
