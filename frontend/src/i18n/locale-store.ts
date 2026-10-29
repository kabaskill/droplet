import { create } from "zustand"
import { initialLocale, LANGUAGE_KEY, type Locale } from "./core"

function readPreference() {
  try {
    return localStorage.getItem(LANGUAGE_KEY)
  } catch {
    return null
  }
}
const initial = initialLocale(readPreference(), navigator.languages)
document.documentElement.lang = initial
export const useLocaleStore = create<{
  locale: Locale
  setLocale: (locale: Locale) => void
}>((set) => ({
  locale: initial,
  setLocale: (locale) => {
    document.documentElement.lang = locale
    set({ locale })
    try {
      localStorage.setItem(LANGUAGE_KEY, locale)
    } catch {
      /* Session preference still works. */
    }
  },
}))
