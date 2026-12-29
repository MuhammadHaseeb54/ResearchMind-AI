"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import {
  Atom,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Compass,
  FileSpreadsheet,
  FileText,
  GitCompareArrows,
  LayoutDashboard,
  Menu,
  MessageSquareText,
  Moon,
  Palette,
  Plus,
  Search,
  Settings,
  Sparkles,
  Sun,
  Table2,
  UploadCloud,
  Waves,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/primitives";

interface NavGroup {
  label: string;
  items: {
    href: string;
    label: string;
    icon: React.ComponentType<{ className?: string }>;
    accent: string;
  }[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      { href: "/", label: "Dashboard", icon: LayoutDashboard, accent: "text-cyan-400" },
      { href: "/upload", label: "Upload Papers", icon: UploadCloud, accent: "text-violet-400" },
      { href: "/library", label: "Research Library", icon: BookOpen, accent: "text-blue-400" },
    ],
  },
  {
    label: "AI Intelligence",
    items: [
      { href: "/summarization", label: "AI Summarization", icon: FileText, accent: "text-fuchsia-400" },
      { href: "/chat", label: "Chat with Paper", icon: MessageSquareText, accent: "text-cyan-400" },
      { href: "/extraction", label: "Info Extraction", icon: Table2, accent: "text-emerald-400" },
    ],
  },
  {
    label: "Synthesis & Export",
    items: [
      { href: "/compare", label: "Paper Comparison", icon: GitCompareArrows, accent: "text-amber-400" },
      { href: "/gaps", label: "Research Gaps", icon: Compass, accent: "text-pink-400" },
      { href: "/assistant", label: "AI Assistant", icon: Sparkles, accent: "text-violet-400" },
      { href: "/reports", label: "Reports & Exports", icon: FileSpreadsheet, accent: "text-emerald-400" },
    ],
  },
  {
    label: "System",
    items: [{ href: "/settings", label: "Settings", icon: Settings, accent: "text-slate-400" }],
  },
];

export const THEME_OPTIONS = [
  {
    id: "violet",
    label: "Cosmic Violet",
    short: "Violet",
    swatch: "from-violet-600 via-purple-500 to-pink-500",
    icon: Palette,
  },
  {
    id: "dark",
    label: "Midnight Aurora",
    short: "Midnight",
    swatch: "from-slate-900 via-indigo-600 to-cyan-500",
    icon: Moon,
  },
  {
    id: "ocean",
    label: "Oceanic Teal",
    short: "Ocean",
    swatch: "from-teal-700 via-cyan-500 to-emerald-400",
    icon: Waves,
  },
  {
    id: "light",
    label: "Crisp Daylight",
    short: "Light",
    swatch: "from-sky-300 via-violet-400 to-fuchsia-400",
    icon: Sun,
  },
] as const;

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);
  const [collapsed, setCollapsed] = React.useState(false);
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const [themeMenuOpen, setThemeMenuOpen] = React.useState(false);
  const [globalQuery, setGlobalQuery] = React.useState("");
  const searchInputRef = React.useRef<HTMLInputElement>(null);

  const [health, setHealth] = React.useState<{
    online: boolean;
    has_hf_token: boolean;
    active_model: string;
  }>({ online: false, has_hf_token: false, active_model: "Zephyr-7B" });

  React.useEffect(() => {
    setMounted(true);
    let active = true;
    api
      .getHealth()
      .then((res) => {
        if (active) {
          setHealth({
            online: true,
            has_hf_token: res.has_hf_token,
            active_model: res.active_model,
          });
        }
      })
      .catch(() => {
        if (active) setHealth((h) => ({ ...h, online: false }));
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  // Ctrl+K / Cmd+K shortcut to focus global paper search
  React.useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = globalQuery.trim();
    router.push(q ? `/library?q=${encodeURIComponent(q)}` : "/library");
  };

  const activeThemeObj =
    THEME_OPTIONS.find((t) => t.id === theme) || THEME_OPTIONS[0];

  const renderNav = (onNavigate?: () => void) => (
    <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
      {NAV_GROUPS.map((group) => (
        <div key={group.label} className="space-y-1">
          {!collapsed ? (
            <p className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--muted-foreground)]">
              {group.label}
            </p>
          ) : null}
          {group.items.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onNavigate}
                title={collapsed ? item.label : undefined}
                className={cn(
                  "relative group flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition-all",
                  active
                    ? "bg-gradient-to-r from-violet-600/25 via-indigo-500/15 to-cyan-500/15 text-[var(--foreground)] border border-violet-400/35 shadow-sm"
                    : "text-[var(--muted-foreground)] hover:bg-[var(--secondary)]/85 hover:text-[var(--foreground)] border border-transparent"
                )}
              >
                {active ? (
                  <span className="absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r-full bg-gradient-to-b from-cyan-400 via-violet-500 to-fuchsia-500" />
                ) : null}
                <Icon
                  className={cn(
                    "h-4 w-4 shrink-0 transition-colors",
                    active ? item.accent : "text-[var(--muted-foreground)] group-hover:text-[var(--foreground)]"
                  )}
                />
                {!collapsed ? <span className="truncate">{item.label}</span> : null}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );

  return (
    <div className="flex min-h-screen w-full">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden lg:flex flex-col border-r border-[var(--sidebar-border)] bg-[var(--sidebar)] backdrop-blur-xl transition-all duration-200 sticky top-0 h-screen shrink-0",
          collapsed ? "w-[74px]" : "w-[258px]"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-[var(--border)] px-3.5">
          <Link href="/" className="flex items-center gap-2.5 overflow-hidden">
            <div className="cta-gradient flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-white shadow-md shadow-violet-500/25">
              <Atom className="h-5 w-5" />
            </div>
            {!collapsed ? (
              <div className="leading-tight">
                <div className="bg-gradient-to-r from-cyan-400 via-violet-400 to-fuchsia-400 bg-clip-text text-sm font-bold tracking-tight text-transparent light:from-violet-700 light:to-cyan-600">
                  ResearchMind AI
                </div>
                <div className="text-[10px] text-[var(--muted-foreground)]">
                  Academic Intelligence
                </div>
              </div>
            ) : null}
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="rounded-lg p-1.5 text-[var(--muted-foreground)] hover:bg-[var(--secondary)] hover:text-[var(--foreground)] cursor-pointer"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        </div>

        {renderNav()}

        {!collapsed ? (
          <div className="border-t border-[var(--border)] p-3">
            <div className="hero-glass rounded-xl border border-[var(--border)] p-3 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-medium text-[var(--foreground)]">AI Engine</span>
                <Badge variant={health.online ? "green" : "red"}>
                  {health.online ? "Online" : "Offline"}
                </Badge>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[var(--muted-foreground)]">LLM Mode</span>
                <Badge variant={health.has_hf_token ? "purple" : "amber"}>
                  {health.has_hf_token ? "HF Live" : "Extractive"}
                </Badge>
              </div>
              <div className="truncate font-mono text-[10px] text-[var(--muted-foreground)]">
                Model: {health.active_model}
              </div>
            </div>
          </div>
        ) : null}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-68 flex-col bg-[var(--sidebar)] border-r border-[var(--border)] h-full backdrop-blur-xl">
            <div className="flex h-16 items-center justify-between border-b border-[var(--border)] px-4">
              <span className="font-bold text-sm flex items-center gap-2">
                <Atom className="h-4 w-4 text-violet-400" />
                ResearchMind AI
              </span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="rounded-md p-1 text-[var(--muted-foreground)]"
                aria-label="Close navigation menu"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {renderNav(() => setMobileOpen(false))}
          </aside>
        </div>
      ) : null}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--background)]/75 px-4 backdrop-blur-xl lg:px-8">
          <div className="flex flex-1 items-center gap-3 max-w-xl">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-[var(--border)] p-1.5 text-[var(--foreground)] lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>

            <form onSubmit={handleGlobalSearch} className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--muted-foreground)]" />
              <input
                ref={searchInputRef}
                value={globalQuery}
                onChange={(e) => setGlobalQuery(e.target.value)}
                placeholder="Search papers, authors, or keywords..."
                className="h-9 w-full rounded-xl border border-[var(--border)] bg-[var(--card)] pl-9 pr-14 text-xs text-[var(--foreground)] placeholder:text-[var(--muted-foreground)] focus:outline-none focus:ring-2 focus:ring-[var(--ring)]"
              />
              <kbd className="pointer-events-none absolute right-2.5 top-2 hidden rounded border border-[var(--border)] bg-[var(--secondary)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--muted-foreground)] sm:inline">
                Ctrl K
              </kbd>
            </form>
          </div>

          <div className="flex items-center gap-2">
            {/* AI Assistant Quick Pill */}
            <Link
              href="/assistant"
              className="hidden md:inline-flex h-9 items-center gap-1.5 rounded-xl border border-violet-500/35 bg-violet-500/15 px-3 text-xs font-medium text-violet-700 dark:text-violet-200 hover:bg-violet-500/25 transition-colors"
            >
              <Sparkles className="h-3.5 w-3.5 text-cyan-500 dark:text-cyan-400" />
              AI Assistant
            </Link>

            {/* Vibrant Gradient Upload CTA */}
            <Link
              href="/upload"
              className="cta-gradient inline-flex h-9 items-center gap-1.5 rounded-xl px-3.5 text-xs font-semibold text-white shadow-md shadow-violet-500/25 hover:opacity-92 transition-all"
            >
              <Plus className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">New Paper</span>
            </Link>

            {/* 4-Mode Theme Switcher */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setThemeMenuOpen((o) => !o)}
                className="inline-flex h-9 items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--card)] px-2.5 text-xs font-medium text-[var(--foreground)] hover:bg-[var(--secondary)] transition-colors cursor-pointer"
                aria-label="Switch color theme mode"
              >
                <span
                  className={cn(
                    "h-3.5 w-3.5 rounded-full bg-gradient-to-br ring-2 ring-white/25",
                    mounted ? activeThemeObj.swatch : "from-violet-600 to-cyan-500"
                  )}
                />
                <span className="hidden sm:inline">
                  {mounted ? activeThemeObj.short : "Theme"}
                </span>
              </button>

              {themeMenuOpen ? (
                <>
                  <div
                    className="fixed inset-0 z-40"
                    onClick={() => setThemeMenuOpen(false)}
                  />
                  <div className="absolute right-0 z-50 mt-2 w-52 rounded-xl border border-[var(--border)] bg-[var(--popover)] p-1.5 shadow-2xl">
                    <p className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--muted-foreground)]">
                      Theme Mode
                    </p>
                    {THEME_OPTIONS.map((opt) => {
                      const Icon = opt.icon;
                      const isActive = mounted && theme === opt.id;
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => {
                            setTheme(opt.id);
                            setThemeMenuOpen(false);
                          }}
                          className={cn(
                            "flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-xs font-medium transition-colors cursor-pointer",
                            isActive
                              ? "bg-violet-500/20 text-[var(--foreground)]"
                              : "text-[var(--muted-foreground)] hover:bg-[var(--secondary)] hover:text-[var(--foreground)]"
                          )}
                        >
                          <span className="flex items-center gap-2">
                            <span
                              className={cn(
                                "h-3.5 w-3.5 rounded-full bg-gradient-to-br",
                                opt.swatch
                              )}
                            />
                            {opt.label}
                          </span>
                          <Icon className="h-3.5 w-3.5 opacity-70" />
                        </button>
                      );
                    })}
                  </div>
                </>
              ) : null}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1460px] flex-1 px-4 py-6 lg:px-8 lg:py-7">
          {children}
        </main>
      </div>
    </div>
  );
}
