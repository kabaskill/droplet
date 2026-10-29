import { useLocaleStore } from "./locale-store"
import { useI18n } from "./use-i18n"

export function LanguagePicker() {
  const { t } = useI18n()
  const { locale, setLocale } = useLocaleStore()
  return (
    <label className="inline-flex max-w-full items-center gap-2 text-xs">
      <span className="sr-only">{t("language")}</span>
      <select
        aria-label={t("language")}
        value={locale}
        className="min-h-9 max-w-full rounded-md border bg-background px-2 text-foreground"
        onChange={(event) =>
          setLocale(event.target.value === "de" ? "de" : "en")
        }
      >
        <option lang="en" value="en">
          English
        </option>
        <option lang="de" value="de">
          Deutsch
        </option>
      </select>
    </label>
  )
}
