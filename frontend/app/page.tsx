"use client";

import { useEffect, useState } from "react";
import ConfigPanel from "@/components/ConfigPanel";
import MetricsCards from "@/components/MetricsCards";
import EquityChart from "@/components/EquityChart";
import DrawdownChart from "@/components/DrawdownChart";
import WinnersLosers from "@/components/WinnersLosers";
import LogsTable from "@/components/LogsTable";
import {
  exportBacktest,
  getBenchmark,
  getMetricOptions,
  runBacktest,
} from "@/lib/api";
import type {
  BacktestRequest,
  BacktestResponse,
  Point,
} from "@/lib/types";

// Sensible defaults so the form is usable immediately on first load.
const DEFAULT_CONFIG: BacktestRequest = {
  start_date: "2021-01-01",
  end_date: "2024-01-01",
  rebalance_frequency: "quarterly",
  portfolio_size: 15,
  position_sizing: "equal",
  sizing_metric: null,
  filters: {
    market_cap_min: null,
    market_cap_max: null,
    roce_min: null,
    pat_positive: true,
  },
  ranking: [{ metric: "roce", order: "desc" }],
  initial_capital: 1_000_000,
};

export default function DashboardPage() {
  const [config, setConfig] = useState<BacktestRequest>(DEFAULT_CONFIG);
  const [metricOptions, setMetricOptions] = useState<string[]>([]);
  const [result, setResult] = useState<BacktestResponse | null>(null);
  const [benchmark, setBenchmark] = useState<Point[] | null>(null);
  const [compareBenchmark, setCompareBenchmark] = useState(true);

  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<"csv" | "excel" | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Load the available metric names once on mount (for filter/ranking dropdowns).
  useEffect(() => {
    getMetricOptions()
      .then(setMetricOptions)
      .catch(() => setMetricOptions(["market_cap", "roce", "roe", "pe", "pat"]));
  }, []);

  // Runs the backtest and, if requested, fetches the benchmark in parallel.
  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, bench] = await Promise.all([
        runBacktest(config),
        compareBenchmark
          ? getBenchmark(
              config.start_date,
              config.end_date,
              config.initial_capital
            ).catch(() => null) // benchmark is a bonus; don't fail the whole run
          : Promise.resolve(null),
      ]);
      setResult(res);
      setBenchmark(bench?.curve ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async (format: "csv" | "excel") => {
    setExporting(format);
    setError(null);
    try {
      await exportBacktest(config, format);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  };

  return (
    <main className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
      {/* Page header */}
      <header className="mb-8 animate-fade-in">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
              Strategy{" "}
              <span className="text-gradient">Backtesting</span>
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground">
              Build a rules-based strategy on Indian (NSE) stocks and see how it
              would have performed — with point-in-time fundamentals (no lookahead
              bias).
            </p>
          </div>
          {result && !loading && (
            <div className="flex items-center gap-2">
              <span className="badge-success">Simulation Complete</span>
            </div>
          )}
        </div>
      </header>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[380px_1fr]">
        {/* Left: configuration */}
        <ConfigPanel
          config={config}
          onChange={setConfig}
          metricOptions={metricOptions}
          onRun={handleRun}
          loading={loading}
          compareBenchmark={compareBenchmark}
          onToggleBenchmark={setCompareBenchmark}
        />

        {/* Right: results */}
        <section className="space-y-6 min-w-0">
          {error && (
            <div
              className="animate-slide-up flex items-start gap-3 rounded-2xl border border-danger/30 bg-danger/10 px-4 py-3.5 text-sm text-danger"
              role="alert"
            >
              <svg
                className="mt-0.5 h-4 w-4 shrink-0"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
                strokeWidth={2}
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                />
              </svg>
              <span>{error}</span>
            </div>
          )}

          {!result && !loading && !error && (
            <div
              className="card-glow flex min-h-[320px] flex-col items-center justify-center p-8 text-center animate-fade-in"
            >
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10 ring-1 ring-primary/20">
                <svg
                  className="h-8 w-8 text-primary"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                  strokeWidth={1.5}
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"
                  />
                </svg>
              </div>
              <p className="text-base font-medium text-foreground">
                Ready to simulate your strategy
              </p>
              <p className="mt-2 max-w-md text-sm text-muted-foreground">
                Configure filters and ranking on the left, then click{" "}
                <span className="font-semibold text-primary">Run Backtest</span>{" "}
                to see performance metrics, charts, and portfolio logs.
              </p>
              <p className="mt-4 text-xs text-muted-foreground/70">
                Tip: seed the database first (
                <code className="rounded-md bg-muted px-1.5 py-0.5 font-mono text-[11px]">
                  python -m scripts.seed_data
                </code>
                )
              </p>
            </div>
          )}

          {loading && (
            <div
              className="card-glow flex min-h-[320px] items-center justify-center p-8 animate-fade-in"
            >
              <div className="flex flex-col items-center gap-4">
                <div className="relative">
                  <div className="h-12 w-12 rounded-full border-2 border-border" />
                  <div
                    className="absolute inset-0 h-12 w-12 animate-spin rounded-full border-2 border-primary border-t-transparent"
                  />
                </div>
                <div className="text-center">
                  <p className="text-sm font-medium text-foreground">
                    Running simulation…
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Applying point-in-time fundamentals and rebalancing rules
                  </p>
                </div>
              </div>
            </div>
          )}

          {result && !loading && (
            <div className="space-y-6">
              <MetricsCards metrics={result.metrics} />

              <div className="flex flex-wrap items-center justify-end gap-2">
                <button
                  onClick={() => handleExport("csv")}
                  disabled={exporting !== null}
                  className="btn-secondary"
                >
                  <svg
                    className="h-4 w-4 text-muted-foreground"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke="currentColor"
                    strokeWidth={2}
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                    />
                  </svg>
                  {exporting === "csv" ? "Exporting…" : "Export CSV"}
                </button>
                <button
                  onClick={() => handleExport("excel")}
                  disabled={exporting !== null}
                  className="btn-secondary"
                >
                  <svg
                    className="h-4 w-4 text-muted-foreground"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke="currentColor"
                    strokeWidth={2}
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                    />
                  </svg>
                  {exporting === "excel" ? "Exporting…" : "Export Excel"}
                </button>
              </div>

              <EquityChart
                equity={result.equity_curve}
                benchmark={compareBenchmark ? benchmark : null}
              />
              <DrawdownChart drawdown={result.drawdown_curve} />
              <WinnersLosers winners={result.winners} losers={result.losers} />
              <LogsTable logs={result.portfolio_logs} />
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
