"use client";

import ThemeToggle from "./ThemeToggle";

function LogoMark() {
  return (
    <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-accent shadow-lg shadow-primary/30">
      <svg
        className="h-5 w-5 text-white"
        fill="none"
        viewBox="0 0 24 24"
        stroke="currentColor"
        strokeWidth={2}
      >
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"
        />
      </svg>
      <div className="absolute inset-0 rounded-xl bg-white/10" />
    </div>
  );
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen bg-background">
      {/* Sidebar — hidden on mobile, visible on lg+ */}
      <aside
        className="fixed inset-y-0 left-0 z-30 hidden w-[260px] flex-col border-r border-sidebar-border bg-sidebar shadow-sidebar lg:flex"
      >
        {/* Brand */}
        <div className="flex items-center gap-3 border-b border-sidebar-border px-5 py-5">
          <LogoMark />
          <div className="min-w-0">
            <p className="text-sm font-bold tracking-tight text-foreground">
              EquityLab
            </p>
            <p className="text-[11px] font-medium text-muted-foreground">
              Backtesting Platform
            </p>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 px-3 py-4">
          <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground/70">
            Workspace
          </p>
          <div
            className="group flex items-center gap-3 rounded-xl border border-primary/20 bg-primary/10 px-3 py-2.5 text-sm font-medium text-primary transition-all duration-200"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/15">
              <svg
                className="h-4 w-4"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"
                />
              </svg>
            </span>
            Strategy Dashboard
          </div>
        </nav>

        {/* Sidebar footer */}
        <div className="border-t border-sidebar-border px-5 py-4">
          <div className="rounded-xl border border-border bg-muted/50 p-3">
            <div className="flex items-center gap-2">
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-success opacity-60" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-success" />
              </span>
              <span className="text-xs font-medium text-muted-foreground">
                NSE Universe Ready
              </span>
            </div>
            <p className="mt-1.5 text-[10px] leading-relaxed text-muted-foreground/80">
              Point-in-time fundamentals · No lookahead bias
            </p>
          </div>
        </div>
      </aside>

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-[260px]">
        {/* Top bar */}
        <header
          className="sticky top-0 z-20 border-b border-border/60 bg-background/80 backdrop-blur-xl"
        >
          <div className="flex h-14 items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3 min-w-0">
              {/* Mobile brand */}
              <div className="flex items-center gap-2.5 lg:hidden">
                <LogoMark />
                <span className="text-sm font-bold text-foreground">EquityLab</span>
              </div>
              <div className="hidden sm:block h-6 w-px bg-border lg:ml-0" />
              <div className="min-w-0 hidden sm:block">
                <p className="text-xs font-medium text-muted-foreground">
                  Analytics
                </p>
                <p className="text-sm font-semibold text-foreground truncate">
                  Equity Backtesting
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <ThemeToggle />
            </div>
          </div>
        </header>

        {/* Page content with subtle background */}
        <div className="relative flex-1">
          <div className="pointer-events-none absolute inset-0 bg-radial-glow" />
          <div className="pointer-events-none absolute inset-0 bg-grid-pattern opacity-[0.35]" />
          <div className="relative">{children}</div>
        </div>
      </div>
    </div>
  );
}
