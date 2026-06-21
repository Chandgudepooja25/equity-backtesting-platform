"use client";

import { useState } from "react";
import type { PortfolioLog } from "@/lib/types";
import { inr, pct } from "@/lib/format";

// Per-rebalance log. Each row expands to reveal that period's holdings + weights.
export default function LogsTable({ logs }: { logs: PortfolioLog[] }) {
  const [open, setOpen] = useState<string | null>(null);

  return (
    <div className="card-glow p-5 sm:p-6 animate-slide-up">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
            </svg>
          </span>
          <div>
            <h3 className="section-title">Rebalance Log</h3>
            <p className="section-subtitle">{logs.length} periods</p>
          </div>
        </div>
        <span className="badge bg-muted text-muted-foreground">
          Click row to expand holdings
        </span>
      </div>
      <div className="overflow-x-auto rounded-xl border border-border">
        <table className="table-modern w-full text-sm">
          <thead className="bg-muted/40">
            <tr>
              <th>Date</th>
              <th className="text-right">Holdings</th>
              <th className="text-right">Start</th>
              <th className="text-right">End</th>
              <th className="text-right">Return</th>
              <th className="w-10" />
            </tr>
          </thead>
          <tbody>
            {logs.map((log) => {
              const isOpen = open === log.rebalance_date;
              return (
                <FragmentRow
                  key={log.rebalance_date}
                  log={log}
                  isOpen={isOpen}
                  onToggle={() =>
                    setOpen(isOpen ? null : log.rebalance_date)
                  }
                />
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function FragmentRow({
  log,
  isOpen,
  onToggle,
}: {
  log: PortfolioLog;
  isOpen: boolean;
  onToggle: () => void;
}) {
  return (
    <>
      <tr
        className="table-row-hover cursor-pointer transition-colors"
        onClick={onToggle}
      >
        <td className="font-semibold text-foreground">{log.rebalance_date}</td>
        <td className="text-right tabular-nums text-muted-foreground">
          {log.num_holdings}
        </td>
        <td className="text-right tabular-nums text-muted-foreground">
          {inr(log.start_value)}
        </td>
        <td className="text-right tabular-nums text-muted-foreground">
          {inr(log.end_value)}
        </td>
        <td
          className={`text-right font-bold tabular-nums ${
            log.period_return >= 0 ? "metric-value-pos" : "metric-value-neg"
          }`}
        >
          {pct(log.period_return)}
        </td>
        <td className="text-right">
          <span
            className={`inline-flex h-7 w-7 items-center justify-center rounded-lg text-primary transition-all duration-200 ${
              isOpen ? "bg-primary/10" : ""
            }`}
          >
            <svg
              className={`h-4 w-4 transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
            </svg>
          </span>
        </td>
      </tr>
      {isOpen && (
        <tr className="bg-muted/30">
          <td colSpan={6} className="px-4 py-4">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
              {log.holdings.map((h) => (
                <div
                  key={h.symbol}
                  className="flex items-center justify-between gap-2 rounded-xl border border-border bg-card px-3 py-2 text-xs shadow-sm transition-colors hover:border-primary/20"
                >
                  <span className="font-semibold text-foreground">
                    {h.symbol.replace(".NS", "")}
                  </span>
                  <span className="tabular-nums text-muted-foreground">
                    {pct(h.weight, 1)}
                  </span>
                  <span
                    className={`tabular-nums font-semibold ${
                      (h.return ?? 0) >= 0 ? "metric-value-pos" : "metric-value-neg"
                    }`}
                  >
                    {pct(h.return)}
                  </span>
                </div>
              ))}
            </div>
          </td>
        </tr>
      )}
    </>
  );
}
