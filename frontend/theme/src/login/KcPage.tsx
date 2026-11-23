import { lazy } from "react"
import DefaultPage from "keycloakify/login/DefaultPage"
import Template from "keycloakify/login/Template"
import type { KcContext } from "./KcContext"
import { useI18n } from "./i18n"
import { DropletIcon, Moon02Icon, Sun01Icon } from "@hugeicons/core-free-icons"
import { ProductIcon } from "@/components/app/ProductIcon"
import { Button } from "@/components/ui/button"
import { buttonVariants } from "@/components/ui/button-variants"
import { translate } from "@/i18n/core"
import { useTheme } from "@/components/theme-provider"

const fields = lazy(() => import("keycloakify/login/UserProfileFormFields"))
const classes = {
  kcHeaderClass: "hidden",
  kcButtonPrimaryClass: buttonVariants({ size: "lg" }),
  kcButtonDefaultClass: buttonVariants({ size: "lg", variant: "outline" }),
  kcFormSocialAccountListButtonClass: buttonVariants({
    size: "lg",
    variant: "outline",
  }),
}

export default function KcPage({ kcContext }: { kcContext: KcContext }) {
  const { i18n } = useI18n({ kcContext })
  const { resolvedTheme, toggleTheme } = useTheme()
  const dark = resolvedTheme === "dark"
  const locale = i18n.currentLanguage.languageTag === "de" ? "de" : "en"
  return (
    <main className="mx-auto flex min-h-svh max-w-md flex-col justify-center gap-4 px-4 py-8">
      <header className="flex items-center gap-2 font-semibold">
        <span className="grid size-8 place-items-center rounded-md bg-primary text-primary-foreground">
          <ProductIcon icon={DropletIcon} />
        </span>
        Droplet
        <Button
          variant="outline"
          size="icon"
          className="ml-auto size-9"
          onClick={toggleTheme}
          aria-label={translate(
            locale,
            dark ? "switchToLight" : "switchToDark"
          )}
        >
          <ProductIcon icon={dark ? Sun01Icon : Moon02Icon} />
        </Button>
      </header>
      <DefaultPage
        kcContext={kcContext}
        i18n={i18n}
        classes={classes}
        Template={Template}
        doUseDefaultCss={false}
        UserProfileFormFields={fields}
        doMakeUserConfirmPassword
      />
    </main>
  )
}
