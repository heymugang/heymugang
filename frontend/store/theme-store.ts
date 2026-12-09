import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

type ThemeState = {
  darkMode: boolean;
  toggleDarkMode: () => void;
};

export const useThemeStore = create<ThemeState>()(
  persist(
    (set) => ({
      darkMode: true,
      toggleDarkMode: () => set((state) => ({ darkMode: !state.darkMode })),
    }),
    {
      name: "heymugang-theme",
      storage: createJSONStorage(() => sessionStorage),
      // Rehydrated from the browser after mount so server and client markup match.
      skipHydration: true,
    }
  )
);
