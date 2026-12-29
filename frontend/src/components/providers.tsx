"use client";

import * as React from "react";
import { ThemeProvider } from "next-themes";
import { Toaster } from "sonner";

export const APP_THEMES = ["violet", "dark", "ocean", "light"] as const;
export type AppThemeMode = (typeof APP_THEMES)[number];

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider
      attribute="class"
      defaultTheme="violet"
      themes={[...APP_THEMES]}
      enableSystem={false}
      storageKey="researchmind-theme-v2"
      disableTransitionOnChange
    >
      {children}
      <Toaster position="bottom-right" richColors closeButton />
    </ThemeProvider>
  );
}
