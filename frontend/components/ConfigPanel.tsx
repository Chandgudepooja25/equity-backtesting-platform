"use client";

import type {
  BacktestRequest,
  PositionSizing,
  RankRule,
  RebalanceFrequency,
  SortOrder,
} from "@/lib/types";

// Controlled form for the entire backtest configuration. The parent owns the
// `config` state; this component only renders inputs and reports changes up via
// `onChange`, keeping the data flow simple and predictable.
export default function ConfigPanel({
  config,
  onChange,
  metricOptions,
  onRun,
  loading,
  compareBenchmark,
  onToggleBenchmark,
}: {
  config: BacktestRequest;
  onChange: (next: BacktestRequest) => void;
  metricOptions: string[];
  onRun: () => void;
  loading: boolean;
  compareBenchmark: boolean;
  onToggleBenchmark: (v: boolean) => void;
}) {
  // Generic helper to patch one top-level field immutably.
  const set = <K extends keyof BacktestRequest>(
    key: K,
    value: BacktestRequest[K]
  ) => onChange({ ...config, [key]: value });

  const setFilter = (patch: Partial<BacktestRequest["filters"]>) =>
    onChange({ ...config, filters: { ...config.filters, ...patch } });

  // --- ranking row helpers (composite ranking builder) ---
  const updateRank = (i: number, patch: Partial<RankRule>) => {
    const ranking = config.ranking.map((r, idx) =>
      idx === i ? { ...r, ...patch } : r
    );
    set("ranking", ranking);
  };
  const addRank = () =>
    set("ranking", [
      ...config.ranking,
      { metric: metricOptions[0] ?? "roce", order: "desc" as SortOrder },
    ]);
  const removeRank = (i: number) =>
    set(
      "ranking",
      config.ranking.filter((_, idx) => idx !== i)
    );

  // Parse a possibly-empty number input into number | null.
  const numOrNull = (v: string): number | null =>
    v.trim() === "" ? null : Number(v);

  return (
    <div className="card-glow sticky top-20 space-y-5 p-5 sm:p-6 animate-slide-up">
      <div>
        <h2 className="section-title">Strategy Configuration</h2>
        <p className="section-subtitle mt-1">
          Define filters and ranking, then run the backtest.
        </p>
      </div>

      {/* Date range */}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label">Start date</label>
          <input
            type="date"
            className="input"
            value={config.start_date}
            onChange={(e) => set("start_date", e.target.value)}
          />
        </div>
        <div>
          <label className="label">End date</label>
          <input
            type="date"
            className="input"
            value={config.end_date}
            onChange={(e) => set("end_date", e.target.value)}
          />
        </div>
      </div>

      {/* Rebalance + portfolio size */}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label">Rebalance</label>
          <select
            className="input"
            value={config.rebalance_frequency}
            onChange={(e) =>
              set("rebalance_frequency", e.target.value as RebalanceFrequency)
            }
          >
            <option value="monthly">Monthly</option>
            <option value="quarterly">Quarterly</option>
            <option value="yearly">Yearly</option>
          </select>
        </div>
        <div>
          <label className="label">Portfolio size</label>
          <input
            type="number"
            min={1}
            className="input"
            value={config.portfolio_size}
            onChange={(e) => set("portfolio_size", Number(e.target.value))}
          />
        </div>
      </div>

      {/* Position sizing */}
      <div>
        <label className="label">Position sizing</label>
        <select
          className="input"
          value={config.position_sizing}
          onChange={(e) =>
            set("position_sizing", e.target.value as PositionSizing)
          }
        >
          <option value="equal">Equal weight</option>
          <option value="market_cap">Market-cap weighted</option>
          <option value="metric">Metric weighted</option>
        </select>
        {config.position_sizing === "metric" && (
          <select
            className="input mt-2"
            value={config.sizing_metric ?? metricOptions[0] ?? ""}
            onChange={(e) => set("sizing_metric", e.target.value)}
          >
            {metricOptions.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        )}
      </div>

      <hr className="divider" />

      {/* Filters */}
      <div className="space-y-3">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M3 4a1 1 0 011-1h16a1 1 0 011 1v2.586a1 1 0 01-.293.707l-6.414 6.414a1 1 0 00-.293.707V17l-4 4v-6.586a1 1 0 00-.293-.707L3.293 7.293A1 1 0 013 6.586V4z" />
            </svg>
          </span>
          <h3 className="section-title">Filters</h3>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Market cap min</label>
            <input
              type="number"
              className="input"
              placeholder="any"
              value={config.filters.market_cap_min ?? ""}
              onChange={(e) =>
                setFilter({ market_cap_min: numOrNull(e.target.value) })
              }
            />
          </div>
          <div>
            <label className="label">Market cap max</label>
            <input
              type="number"
              className="input"
              placeholder="any"
              value={config.filters.market_cap_max ?? ""}
              onChange={(e) =>
                setFilter({ market_cap_max: numOrNull(e.target.value) })
              }
            />
          </div>
        </div>
        <div>
          <label className="label">ROCE min (%)</label>
          <input
            type="number"
            className="input"
            placeholder="any"
            value={config.filters.roce_min ?? ""}
            onChange={(e) => setFilter({ roce_min: numOrNull(e.target.value) })}
          />
        </div>
        <label className="flex items-center gap-3 rounded-xl border border-border bg-muted/30 px-3 py-2.5 text-sm text-muted-foreground transition-colors hover:bg-muted/50 cursor-pointer">
          <input
            type="checkbox"
            className="checkbox-modern"
            checked={config.filters.pat_positive}
            onChange={(e) => setFilter({ pat_positive: e.target.checked })}
          />
          Only profitable companies (PAT &gt; 0)
        </label>
      </div>

      <hr className="divider" />

      {/* Ranking builder */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-accent/10 text-accent">
              <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4" />
              </svg>
            </span>
            <h3 className="section-title">Ranking (composite)</h3>
          </div>
          <button
            type="button"
            onClick={addRank}
            className="btn-ghost text-primary hover:text-primary"
          >
            + Add metric
          </button>
        </div>
        <div className="space-y-2">
          {config.ranking.map((rule, i) => (
            <div
              key={i}
              className="flex items-center gap-2 rounded-xl border border-border bg-muted/20 p-2 transition-colors hover:border-primary/20"
            >
              <select
                className="input flex-1 border-0 bg-transparent shadow-none focus:ring-0"
                value={rule.metric}
                onChange={(e) => updateRank(i, { metric: e.target.value })}
              >
                {metricOptions.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
              <select
                className="input w-28 border-0 bg-transparent shadow-none focus:ring-0"
                value={rule.order}
                onChange={(e) =>
                  updateRank(i, { order: e.target.value as SortOrder })
                }
              >
                <option value="desc">High→Low</option>
                <option value="asc">Low→High</option>
              </select>
              {config.ranking.length > 1 && (
                <button
                  type="button"
                  onClick={() => removeRank(i)}
                  className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-danger/10 hover:text-danger"
                  aria-label="Remove"
                >
                  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      <hr className="divider" />

      {/* Capital + benchmark toggle */}
      <div>
        <label className="label">Initial capital (₹)</label>
        <input
          type="number"
          className="input font-mono"
          value={config.initial_capital}
          onChange={(e) => set("initial_capital", Number(e.target.value))}
        />
      </div>
      <label className="flex items-center gap-3 rounded-xl border border-border bg-muted/30 px-3 py-2.5 text-sm text-muted-foreground transition-colors hover:bg-muted/50 cursor-pointer">
        <input
          type="checkbox"
          className="checkbox-modern"
          checked={compareBenchmark}
          onChange={(e) => onToggleBenchmark(e.target.checked)}
        />
        Compare against Nifty 50
      </label>

      <button
        type="button"
        onClick={onRun}
        disabled={loading}
        className="btn-primary w-full"
      >
        {loading ? (
          <>
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-primary-foreground/30 border-t-primary-foreground" />
            Running backtest…
          </>
        ) : (
          <>
            <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.455.891l3.197-2.132a1 1 0 000-1.736z" />
              <path strokeLinecap="round" strokeLinejoin="round" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Run Backtest
          </>
        )}
      </button>
    </div>
  );
}
