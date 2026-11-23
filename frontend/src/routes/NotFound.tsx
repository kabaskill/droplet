import { Link } from "@tanstack/react-router"
import { useI18n } from "@/i18n/use-i18n"
import { DisplayPreferences } from "@/i18n/DisplayPreferences"

export function NotFound() {
  const { t } = useI18n()
  return (
    <main className="space-y-4 p-6">
      <DisplayPreferences />
      <h1>{t("notFound")}</h1>
      <Link to="/">{t("returnExplore")}</Link>
    </main>
  )
}
