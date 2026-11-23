import { Moon02Icon, Sun01Icon } from "@hugeicons/core-free-icons"
import { ProductIcon } from "@/components/app/ProductIcon"
import { useTheme } from "@/components/theme-provider"
import { Button } from "@/components/ui/button"
import { useLocaleStore } from "./locale-store"
import { useI18n } from "./use-i18n"

export function DisplayPreferences() {
  const { t } = useI18n()
  const { locale, setLocale } = useLocaleStore()
  const { resolvedTheme, toggleTheme } = useTheme()
  const dark = resolvedTheme === "dark"
  const label = t(dark ? "switchToLight" : "switchToDark")
  return (
    <div className="grid grid-cols-[1fr_auto] max-w-full items-center gap-2">
      <label className="inline-flex w-full items-center gap-2 text-xs">
        <span className="sr-only">{t("language")}</span>
        <select
          aria-label={t("language")}
          value={locale}
          className="min-h-9 w-full rounded-md border bg-background px-2 text-foreground"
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
      <Button
        type="button"
        variant="outline"
        size="icon"
        className="size-9 shrink-0"
        onClick={toggleTheme}
        aria-keyshortcuts="d"
        aria-label={label}
        title={label + " (D)"}
      >
        <ProductIcon icon={dark ? Sun01Icon : Moon02Icon} />
      </Button>
    </div>
  )
}
