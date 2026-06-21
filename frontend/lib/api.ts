// Thin, typed client for the FastAPI backend.
// All network calls live here so components never deal with fetch/URLs directly.

import type {
  BacktestRequest,
  BacktestResponse,
  BenchmarkResponse,
  Company,
} from "./types";

// Base URL of the backend. Override with NEXT_PUBLIC_API_URL in a .env.local file.
const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Small helper: throws a readable error if the response isn't OK, otherwise
// parses JSON. The backend returns {detail: "..."} on handled errors.
async function asJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* response had no JSON body */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function getCompanies(): Promise<Company[]> {
  return asJson<Company[]>(await fetch(`${API_BASE}/companies`));
}

export async function getMetricOptions(): Promise<string[]> {
  const data = await asJson<{ metrics: string[] }>(
    await fetch(`${API_BASE}/metrics-options`)
  );
  return data.metrics;
}

export async function runBacktest(
  req: BacktestRequest
): Promise<BacktestResponse> {
  return asJson<BacktestResponse>(
    await fetch(`${API_BASE}/backtest`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
    })
  );
}

export async function getBenchmark(
  start: string,
  end: string,
  initialCapital: number
): Promise<BenchmarkResponse> {
  const qs = new URLSearchParams({
    start,
    end,
    initial_capital: String(initialCapital),
  });
  return asJson<BenchmarkResponse>(
    await fetch(`${API_BASE}/benchmark?${qs.toString()}`)
  );
}

// Export hits the file-download endpoint and triggers a browser download.
export async function exportBacktest(
  req: BacktestRequest,
  format: "csv" | "excel"
): Promise<void> {
  const res = await fetch(`${API_BASE}/backtest/export?format=${format}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    throw new Error(`Export failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = format === "csv" ? "backtest_logs.csv" : "backtest_logs.xlsx";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export { API_BASE };
