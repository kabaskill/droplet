import { formatters } from "./core"
import { useLocaleStore } from "./locale-store"

// Language affects formatting, never the display timezone or canonical API data.
const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone
export function useI18n() {
  const locale = useLocaleStore((state) => state.locale)
  return formatters(locale, timeZone)
}
