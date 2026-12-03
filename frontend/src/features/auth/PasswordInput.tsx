import { ViewIcon, ViewOffIcon } from "@hugeicons/core-free-icons"
import { ProductIcon } from "@/components/app/ProductIcon"
import { cn } from "@/lib/utils"
import { useState, type ComponentProps } from "react"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"

export function PasswordInput({
  className,
  ...props
}: ComponentProps<typeof Input>) {
  const [visible, setVisible] = useState(false)
  const { t } = useI18n()
  return (
    <div className="relative">
      <Input
        {...props}
        type={visible ? "text" : "password"}
        className={cn("min-h-12 pe-12 text-base md:text-base", className)}
      />
      <Button
        type="button"
        variant="ghost"
        className="absolute inset-y-0 end-0 size-12 rounded-s-none text-foreground/75 hover:text-foreground"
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
