"use client";

import type { Performer } from "@/lib/types";
import { pct } from "@/lib/format";

// Two compact tables: best and worst individual holding periods across the run.
export default function WinnersLosers({
  winners,
  losers,
}: {
  winners: Performer[];
  losers: Performer[];
}) {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <PerformerTable title="Top Winners" rows={winners} positive />
      <PerformerTable title="Top Losers" rows={losers} positive={false} />
    </div>
  );
}

function PerformerTable({
  title,
  rows,
  positive,
}: {
  title: string;
  rows: Performer[];
  positive: boolean;
}) {
  return (
    <div className="card-glow p-5 sm:p-6 animate-slide-up">
      <div className="mb-4 flex items-center gap-2">
        <span
          className={`flex h-8 w-8 items-center justify-center rounded-lg ${
            positive ? "bg-success/10 text-success" : "bg-danger/10 text-danger"
          }`}
        >
          {positive ? (
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 10l7-7m0 0l7 7m-7-7v18" />
            </svg>
          ) : (
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M19 14l-7 7m0 0l-7-7m7 7V3" />
            </svg>
          )}
        </span>
        <h3 className="section-title">{title}</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="table-modern w-full text-sm">
          <thead>
            <tr>
              <th>Symbol</th>
              <th>Period</th>
              <th className="text-right">Return</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td colSpan={3} className="py-6 text-center text-muted-foreground">
                  No data
                </td>
              </tr>
            )}
            {rows.map((r, i) => (
              <tr key={`${r.symbol}-${r.period}-${i}`} className="table-row-hover">
                <td className="font-semibold text-foreground">
                  <span className="inline-flex items-center gap-2">
                    <span className="font-mono text-xs text-muted-foreground">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    {r.symbol.replace(".NS", "")}
                  </span>
                </td>
                <td className="text-muted-foreground">{r.period}</td>
                <td
                  className={`text-right font-bold tabular-nums ${
                    positive ? "metric-value-pos" : "metric-value-neg"
                  }`}
                >
                  {pct(r.return)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
