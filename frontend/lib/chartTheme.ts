export type ChartTheme = {
  grid: string;
  axis: string;
  tooltipBg: string;
  tooltipBorder: string;
  tooltipText: string;
  strategy: string;
  benchmark: string;
  drawdown: string;
  drawdownFillStart: number;
  drawdownFillEnd: number;
};

export function getChartTheme(isDark: boolean): ChartTheme {
  return {
    grid: isDark ? "#1e293b" : "#e2e8f0",
    axis: isDark ? "#64748b" : "#94a3b8",
    tooltipBg: isDark ? "#1e293b" : "#ffffff",
    tooltipBorder: isDark ? "#334155" : "#e2e8f0",
    tooltipText: isDark ? "#f1f5f9" : "#334155",
    strategy: isDark ? "#60a5fa" : "#2563eb",
    benchmark: isDark ? "#fbbf24" : "#f59e0b",
    drawdown: isDark ? "#f87171" : "#e11d48",
    drawdownFillStart: isDark ? 0.08 : 0.05,
    drawdownFillEnd: isDark ? 0.35 : 0.45,
  };
}
