import { Link } from "@tanstack/react-router"
import { useI18n } from "@/i18n/use-i18n"
import { LanguagePicker } from "@/i18n/LanguagePicker"

export function NotFound() {
  const { t } = useI18n()
  return (
    <main className="space-y-4 p-6">
      <LanguagePicker />
      <h1>{t("notFound")}</h1>
      <Link to="/">{t("returnExplore")}</Link>
    </main>
  )
}
