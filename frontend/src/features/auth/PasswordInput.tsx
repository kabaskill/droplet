import { ViewIcon, ViewOffIcon } from "@hugeicons/core-free-icons"
import { ProductIcon } from "@/components/app/ProductIcon"
import { cn } from "@/lib/utils"
import { useState, type ComponentProps } from "react"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"

export function PasswordInput({
  className,
  compact = false,
  ...props
}: ComponentProps<typeof Input> & { compact?: boolean }) {
  const [visible, setVisible] = useState(false)
  const { t } = useI18n()
  return (
    <div className="relative">
      <Input
        {...props}
        type={visible ? "text" : "password"}
        className={cn(
          compact
            ? "h-10 min-h-10 pe-10 text-base md:text-sm [@media(pointer:coarse)]:min-h-12 [@media(pointer:coarse)]:pe-12"
            : "min-h-12 pe-12 text-base md:text-base",
          className
        )}
      />
      <Button
        type="button"
        variant="ghost"
        className={cn(
          "absolute inset-y-0 end-0 rounded-s-none text-foreground/75 hover:text-foreground",
          compact ? "h-full w-10 [@media(pointer:coarse)]:w-12" : "size-12"
        )}
        aria-pressed={visible}
        aria-label={t(visible ? "hidePasswordLabel" : "showPasswordLabel")}
        onClick={() => setVisible(!visible)}
      >
        <span aria-hidden="true">
          <ProductIcon icon={visible ? ViewOffIcon : ViewIcon} size={20} />
        </span>
      </Button>
    </div>
  )
}
