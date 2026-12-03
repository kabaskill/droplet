import { useState, type ComponentProps } from "react"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { useI18n } from "@/i18n/use-i18n"

export function PasswordInput(props: ComponentProps<typeof Input>) {
  const [visible, setVisible] = useState(false)
  const { t } = useI18n()
  return (
    <div className="flex items-center gap-2">
      <Input
        {...props}
        type={visible ? "text" : "password"}
        className="min-h-12 text-base md:text-base"
      />
      <Button
        type="button"
        variant="outline"
        className="min-h-12"
        aria-pressed={visible}
        aria-label={t(visible ? "hidePasswordLabel" : "showPasswordLabel")}
        onClick={() => setVisible(!visible)}
      >
        {t(visible ? "hidePassword" : "showPassword")}
      </Button>
    </div>
  )
}
