// Shared TypeScript types mirroring the backend's JSON contract (schemas.py).
// Keeping these in one place means every component is fully typed against the API.

export type RebalanceFrequency = "monthly" | "quarterly" | "yearly";
export type PositionSizing = "equal" | "market_cap" | "metric";
export type SortOrder = "asc" | "desc";

export interface RankRule {
  metric: string;
  order: SortOrder;
}

export interface Filters {
  market_cap_min?: number | null;
  market_cap_max?: number | null;
  roce_min?: number | null;
  pat_positive: boolean;
}

export interface BacktestRequest {
  start_date: string; // "YYYY-MM-DD"
  end_date: string;
  rebalance_frequency: RebalanceFrequency;
  portfolio_size: number;
  position_sizing: PositionSizing;
  sizing_metric?: string | null;
  filters: Filters;
  ranking: RankRule[];
  initial_capital: number;
}

export interface Point {
  date: string;
  value: number;
}

export interface Metrics {
  total_return: number;
  cagr: number;
  volatility: number;
  sharpe: number;
  max_drawdown: number;
}

export interface Holding {
  symbol: string;
  name?: string | null;
  weight: number;
  entry_price?: number | null;
  exit_price?: number | null;
  return?: number | null;
}

export interface PortfolioLog {
  rebalance_date: string;
  num_holdings: number;
  start_value: number;
  end_value: number;
  period_return: number;
  holdings: Holding[];
  top_winners: Holding[];
  top_losers: Holding[];
}

export interface Performer {
  symbol: string;
  name?: string | null;
  period: string;
  return: number;
}

export interface BacktestResponse {
  equity_curve: Point[];
  drawdown_curve: Point[];
  metrics: Metrics;
  portfolio_logs: PortfolioLog[];
  winners: Performer[];
  losers: Performer[];
}

export interface Company {
  id: number;
  symbol: string;
  name?: string | null;
  sector?: string | null;
}

export interface BenchmarkResponse {
  benchmark: string;
  curve: Point[];
}
