"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Point } from "@/lib/types";
import { inr } from "@/lib/format";
import { getChartTheme } from "@/lib/chartTheme";
import { useTheme } from "./ThemeProvider";

// Overlays the strategy equity curve with the (optional) Nifty 50 benchmark.
// We merge both series on `date` so Recharts can draw two lines on one axis.
export default function EquityChart({
  equity,
  benchmark,
}: {
  equity: Point[];
  benchmark?: Point[] | null;
}) {
  const { isDark } = useTheme();
  const theme = getChartTheme(isDark);

  const benchMap = new Map((benchmark ?? []).map((p) => [p.date, p.value]));
  const data = equity.map((p) => ({
    date: p.date,
    strategy: p.value,
    benchmark: benchMap.get(p.date) ?? null,
  }));

  return (
    <div className="card-glow p-5 sm:p-6 animate-slide-up">
      <div className="mb-5 flex items-center justify-between gap-4">
        <div>
          <h3 className="section-title">Equity Curve</h3>
          <p className="section-subtitle mt-0.5">
            {benchmark ? "Strategy performance vs Nifty 50 benchmark" : "Strategy portfolio value over time"}
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="h-2 w-2 rounded-full bg-primary" />
            Strategy
          </span>
          {benchmark && benchmark.length > 0 && (
            <span className="flex items-center gap-1.5 text-muted-foreground">
              <span className="h-2 w-2 rounded-full bg-warning" />
              Nifty 50
            </span>
          )}
        </div>
      </div>
      <ResponsiveContainer width="100%" height={340}>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 4 }}>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke={theme.grid}
            vertical={false}
          />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: theme.axis }}
            minTickGap={48}
            axisLine={{ stroke: theme.grid }}
            tickLine={{ stroke: theme.grid }}
          />
          <YAxis
            tick={{ fontSize: 11, fill: theme.axis }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `${(v / 100000).toFixed(1)}L`}
            width={52}
          />
          <Tooltip
            formatter={(v: number) => inr(v)}
            labelStyle={{ color: theme.tooltipText, fontWeight: 600 }}
            contentStyle={{
              borderRadius: 12,
              fontSize: 12,
              backgroundColor: theme.tooltipBg,
              border: `1px solid ${theme.tooltipBorder}`,
              boxShadow: "0 8px 24px -4px rgb(0 0 0 / 0.15)",
            }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line
            type="monotone"
            dataKey="strategy"
            name="Strategy"
            stroke={theme.strategy}
            strokeWidth={2.5}
            dot={false}
            activeDot={{ r: 4, strokeWidth: 0 }}
          />
          {benchmark && benchmark.length > 0 && (
            <Line
              type="monotone"
              dataKey="benchmark"
              name="Nifty 50"
              stroke={theme.benchmark}
              strokeWidth={2}
              strokeDasharray="6 4"
              dot={false}
              connectNulls
              activeDot={{ r: 4, strokeWidth: 0 }}
            />
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
