import type { ReactNode } from "react"
import { AlertDialog } from "radix-ui"
import { PinIcon, StarIcon } from "@hugeicons/core-free-icons"
import { Button } from "@/components/ui/button"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import { useI18n } from "@/i18n/use-i18n"
import type { Location } from "@/services/discovery-api"
import { ProductIcon } from "./ProductIcon"

type Surface = "overview" | "sidebar"
export type RenderPlaceActions = (
  place: Pick<Location, "id" | "name">,
  surface: Surface
) => ReactNode
type PlaceAction = "save" | "remove" | "pin" | "unpin"

function ActionButton({
  icon,
  label,
  disabled,
  confirmation,
  onClick,
}: {
  icon: typeof StarIcon
  label: string
  disabled: boolean
  confirmation?: { description: string; action: string }
  onClick: () => void
}) {
  const { t } = useI18n()
  const button = (
    <Button
      variant="ghost"
      size="icon-lg"
      type="button"
      className={
        confirmation ? "bg-primary/10 text-primary" : "text-muted-foreground"
      }
      aria-label={label}
      disabled={disabled}
      onClick={confirmation ? undefined : onClick}
    >
      <ProductIcon icon={icon} />
    </Button>
  )
  return (
    <AlertDialog.Root>
      <Tooltip>
        <TooltipTrigger asChild>
          {confirmation ? (
            <AlertDialog.Trigger asChild>{button}</AlertDialog.Trigger>
          ) : (
            button
          )}
        </TooltipTrigger>
        <TooltipContent>{label}</TooltipContent>
      </Tooltip>
      {confirmation && (
        <AlertDialog.Portal>
          <AlertDialog.Overlay className="fixed inset-0 z-50 bg-black/60" />
          <AlertDialog.Content className="fixed top-1/2 left-1/2 z-50 w-[min(24rem,calc(100%-2rem))] -translate-1/2 rounded-xl border bg-card p-5 text-card-foreground shadow-xl">
            <AlertDialog.Title className="text-lg font-semibold">
              {label}
            </AlertDialog.Title>
            <AlertDialog.Description className="my-3 text-sm text-muted-foreground">
              {confirmation.description}
            </AlertDialog.Description>
            <div className="mt-5 flex justify-end gap-2">
              <AlertDialog.Cancel asChild>
                <Button variant="outline">{t("cancel")}</Button>
              </AlertDialog.Cancel>
              <AlertDialog.Action asChild>
                <Button disabled={disabled} onClick={onClick}>
                  {confirmation.action}
                </Button>
              </AlertDialog.Action>
            </div>
          </AlertDialog.Content>
        </AlertDialog.Portal>
      )}
    </AlertDialog.Root>
  )
}

export function PlaceActions({
  name,
  surface,
  saved,
  pinned,
  busy,
  change,
}: {
  name: string
  surface: Surface
  saved: boolean
  pinned: boolean
  busy: boolean
  change: (action: PlaceAction) => void
}) {
  const { t } = useI18n()
  if (surface === "sidebar" && !saved) return null
  return (
    <div className="flex shrink-0 items-center gap-1">
      <ActionButton
        icon={StarIcon}
        label={t(saved ? "removeSavedNamed" : "saveNamed", { place: name })}
        disabled={busy}
        confirmation={
          saved
            ? {
                description: t(
                  pinned ? "removePinnedDescription" : "removeSavedDescription",
                  { place: name }
                ),
                action: t("removeSaved"),
              }
            : undefined
        }
        onClick={() => change(saved ? "remove" : "save")}
      />
      {saved && (pinned || surface === "overview") && (
        <ActionButton
          icon={PinIcon}
          label={t(pinned ? "unpinNamed" : "setDefaultNamed", { place: name })}
          disabled={busy}
          confirmation={
            pinned
              ? {
                  description: t("unpinDescription", { place: name }),
                  action: t("unpin"),
                }
              : undefined
          }
          onClick={() => change(pinned ? "unpin" : "pin")}
        />
      )}
    </div>
  )
}
