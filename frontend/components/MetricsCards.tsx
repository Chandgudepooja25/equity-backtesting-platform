"use client";

import type { ReactNode } from "react";
import type { Metrics } from "@/lib/types";
import { pct } from "@/lib/format";

const METRIC_ICONS: Record<string, ReactNode> = {
  CAGR: (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
    </svg>
  ),
  "Total Return": (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  ),
  "Sharpe Ratio": (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
    </svg>
  ),
  "Max Drawdown": (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M13 17h8m0 0V9m0 8l-8-8-4 4-6-6" />
    </svg>
  ),
  Volatility: (
    <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M7 12l3-3 3 3 4-4M8 21l4-4 4 4M3 4h18M4 4h16v12a1 1 0 01-1 1H5a1 1 0 01-1-1V4z" />
    </svg>
  ),
};

// Five headline KPI cards. Color hints: green = good, red = drawdown.
export default function MetricsCards({ metrics }: { metrics: Metrics }) {
  const cards: {
    label: string;
    value: string;
    tone?: "pos" | "neg" | "neutral";
  }[] = [
    { label: "CAGR", value: pct(metrics.cagr), tone: toneOf(metrics.cagr) },
    {
      label: "Total Return",
      value: pct(metrics.total_return),
      tone: toneOf(metrics.total_return),
    },
    { label: "Sharpe Ratio", value: metrics.sharpe.toFixed(2), tone: toneOf(metrics.sharpe) },
    {
      label: "Max Drawdown",
      value: pct(metrics.max_drawdown),
      tone: "neg",
    },
    { label: "Volatility", value: pct(metrics.volatility), tone: "neutral" },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5 sm:gap-4">
      {cards.map((c, i) => (
        <div
          key={c.label}
          className={`card-interactive group relative overflow-hidden p-4 sm:p-5 animate-slide-up opacity-0 stagger-${i + 1}`}
          style={{ animationFillMode: "forwards" }}
        >
          <div className="absolute -right-4 -top-4 h-16 w-16 rounded-full bg-primary/5 transition-transform duration-300 group-hover:scale-150" />
          <div className="flex items-center gap-2">
            <span
              className={`flex h-8 w-8 items-center justify-center rounded-lg ${
                c.tone === "pos"
                  ? "bg-success/10 text-success"
                  : c.tone === "neg"
                  ? "bg-danger/10 text-danger"
                  : "bg-primary/10 text-primary"
              }`}
            >
              {METRIC_ICONS[c.label]}
            </span>
            <div className="label !mb-0">{c.label}</div>
          </div>
          <div
            className={`mt-3 text-2xl font-bold tracking-tight sm:text-[1.75rem] ${
              c.tone === "pos"
                ? "metric-value-pos"
                : c.tone === "neg"
                ? "metric-value-neg"
                : "metric-value-neutral"
            }`}
          >
            {c.value}
          </div>
        </div>
      ))}
    </div>
  );
}

function toneOf(v: number): "pos" | "neg" | "neutral" {
  if (v > 0) return "pos";
  if (v < 0) return "neg";
  return "neutral";
}
