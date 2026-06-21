"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Point } from "@/lib/types";
import { pct } from "@/lib/format";
import { getChartTheme } from "@/lib/chartTheme";
import { useTheme } from "./ThemeProvider";

// Drawdown is always <= 0, so we fill the area red below the zero line to make
// "pain periods" visually obvious.
export default function DrawdownChart({ drawdown }: { drawdown: Point[] }) {
  const { isDark } = useTheme();
  const theme = getChartTheme(isDark);
  const gradientId = `ddFill-${isDark ? "dark" : "light"}`;

  return (
    <div className="card-glow p-5 sm:p-6 animate-slide-up">
      <div className="mb-5">
        <h3 className="section-title">Drawdown</h3>
        <p className="section-subtitle mt-0.5">
          Peak-to-trough decline from portfolio highs
        </p>
      </div>
      <ResponsiveContainer width="100%" height={240}>
        <AreaChart
          data={drawdown}
          margin={{ top: 8, right: 16, bottom: 8, left: 4 }}
        >
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop
                offset="0%"
                stopColor={theme.drawdown}
                stopOpacity={theme.drawdownFillStart}
              />
              <stop
                offset="100%"
                stopColor={theme.drawdown}
                stopOpacity={theme.drawdownFillEnd}
              />
            </linearGradient>
          </defs>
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
            tickFormatter={(v) => `${(v * 100).toFixed(0)}%`}
            width={52}
          />
          <Tooltip
            formatter={(v: number) => pct(v)}
            labelStyle={{ color: theme.tooltipText, fontWeight: 600 }}
            contentStyle={{
              borderRadius: 12,
              fontSize: 12,
              backgroundColor: theme.tooltipBg,
              border: `1px solid ${theme.tooltipBorder}`,
              boxShadow: "0 8px 24px -4px rgb(0 0 0 / 0.15)",
            }}
          />
          <Area
            type="monotone"
            dataKey="value"
            stroke={theme.drawdown}
            strokeWidth={2}
            fill={`url(#${gradientId})`}
            activeDot={{ r: 4, strokeWidth: 0, fill: theme.drawdown }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
