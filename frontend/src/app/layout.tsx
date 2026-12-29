import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";
import { AppShell } from "@/components/layout/app-shell";

export const metadata: Metadata = {
  title: "ResearchMind AI — Research Paper Analysis & Intelligence Platform",
  description:
    "AI-powered academic paper intelligence workspace with PDF extraction, OCR, persistent FAISS RAG chat, structured summarization, comparison, gap analysis, and professional report exports.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="font-sans antialiased aurora-canvas min-h-screen">
        <Providers>
          <AppShell>{children}</AppShell>
        </Providers>
      </body>
    </html>
  );
}
