import { create } from "zustand"
export const useAppStore = create<{
  sidebarOpen: boolean
  setSidebarOpen: (open: boolean) => void
}>((set) => ({
  sidebarOpen: true,
  setSidebarOpen: (sidebarOpen) => set({ sidebarOpen }),
}))
