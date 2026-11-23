import { createRoot } from "react-dom/client"
import { ThemeProvider } from "@/components/theme-provider"
import "./login.css"
import KcPage from "./login/KcPage"
import type { KcContext } from "./login/KcContext"

const context = (window as Window & { kcContext?: KcContext }).kcContext
if (context) {
  createRoot(document.getElementById("root")!).render(
    <ThemeProvider>
      <KcPage kcContext={context} />
    </ThemeProvider>
  )
}
