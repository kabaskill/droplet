import { lazy, type ComponentProps } from "react"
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

function FormTemplate(props: ComponentProps<typeof Template>) {
  return (
    <Template
      {...props}
      i18n={{ ...props.i18n, enabledLanguages: [] }}
      displayRequiredFields={
        props.kcContext.pageId !== "register.ftl" && props.displayRequiredFields
      }
    />
  )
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
        <span className="me-auto">Droplet</span>
        {i18n.enabledLanguages.length > 1 && (
          <select
            aria-label={i18n.msgStr("languages")}
            className="h-9 rounded-md border border-muted-foreground bg-background px-2 text-sm font-medium text-foreground focus-visible:outline-2 focus-visible:outline-primary"
            value={
              i18n.enabledLanguages.find(
                ({ languageTag }) =>
                  languageTag === i18n.currentLanguage.languageTag
              )?.href
            }
            onChange={(event) =>
              window.location.assign(event.currentTarget.value)
            }
          >
            {i18n.enabledLanguages.map(({ languageTag, label, href }) => (
              <option key={languageTag} lang={languageTag} value={href}>
                {label}
              </option>
            ))}
          </select>
        )}
        <Button
          variant="outline"
          size="icon"
          className="size-9"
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
        Template={FormTemplate}
        doUseDefaultCss={false}
        UserProfileFormFields={fields}
        doMakeUserConfirmPassword
      />
    </main>
  )
}
