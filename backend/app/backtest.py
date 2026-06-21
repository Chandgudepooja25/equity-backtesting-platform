"""
backtest.py — THE CORE
======================
This module simulates running a rules-based equity strategy through history and
reports how it would have performed. It is deliberately heavily commented because
every step matters and must be defensible.

THE BIG PICTURE (read this once and the code below is easy):

    Start with some cash. On a schedule (monthly/quarterly/yearly) we "rebalance":
        1. Look at the fundamentals that were PUBLIC on that date (no cheating).
        2. Keep only companies that pass our filters (e.g. ROCE > 15, PAT > 0).
        3. Rank the survivors by one or more metrics and pick the best N.
        4. Split our money across them by some weighting rule.
        5. Buy at that day's close price, then HOLD until the next rebalance,
           tracking the portfolio's value every trading day.
        6. At the next rebalance, our new cash = the portfolio's current value
           (gains compound forward), and we repeat.

    At the end we stitch together a daily equity curve and compute metrics
    (CAGR, Sharpe, drawdown, etc.) from it.

THE ONE RULE THAT KEEPS US HONEST:
    At each rebalance we only read FundamentalData where
        available_date <= rebalance_date.
    That is the no-lookahead-bias guarantee (see models.py for why).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal, Optional

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app import metrics
from app.models import Company, FundamentalData, StockPrice

# --------------------------------------------------------------------------- #
# Configuration objects (plain dataclasses; the API layer maps Pydantic -> these)
# --------------------------------------------------------------------------- #

# The fundamental columns a user is allowed to filter / rank / size on.
NUMERIC_METRICS = [
    "market_cap",
    "roce",
    "roe",
    "pe",
    "pat",
    "revenue",
    "eps",
    "debt_to_equity",
    "profit_margin",
    "pb",
]


@dataclass
class Filters:
    """Hard screens applied identically at every rebalance."""

    market_cap_min: Optional[float] = None
    market_cap_max: Optional[float] = None
    roce_min: Optional[float] = None
    pat_positive: bool = False


@dataclass
class RankRule:
    """One ranking criterion. Several combine into a composite rank."""

    metric: str
    order: Literal["asc", "desc"] = "desc"


@dataclass
class BacktestConfig:
    start_date: date
    end_date: date
    rebalance_frequency: Literal["monthly", "quarterly", "yearly"] = "monthly"
    portfolio_size: int = 20
    position_sizing: Literal["equal", "market_cap", "metric"] = "equal"
    sizing_metric: Optional[str] = None  # required when position_sizing == "metric"
    filters: Filters = field(default_factory=Filters)
    ranking: list[RankRule] = field(default_factory=lambda: [RankRule("roce", "desc")])
    initial_capital: float = 1_000_000.0


# --------------------------------------------------------------------------- #
# Step 1 — rebalance schedule
# --------------------------------------------------------------------------- #


def generate_rebalance_dates(
    start: date, end: date, frequency: str
) -> list[pd.Timestamp]:
    """
    Produce the list of dates on which we re-pick the portfolio.

    We use pandas date_range with a "period start" frequency so each rebalance
    lands on the first calendar day of the month/quarter/year; the price lookup
    later snaps to the nearest prior trading day, so weekends/holidays are fine.
    """
    freq_map = {
        "monthly": "MS",   # Month Start
        "quarterly": "QS",  # Quarter Start
        "yearly": "YS",    # Year Start
    }
    if frequency not in freq_map:
        raise ValueError(f"Unknown rebalance_frequency: {frequency}")

    dates = pd.date_range(start=start, end=end, freq=freq_map[frequency])
    # Always include the start date itself so we are invested from day one.
    start_ts = pd.Timestamp(start)
    if len(dates) == 0 or dates[0] > start_ts:
        dates = pd.DatetimeIndex([start_ts]).append(dates)
    return list(dates)


# --------------------------------------------------------------------------- #
# Step 0 — load everything we need from the DB once (fast, avoids per-day queries)
# --------------------------------------------------------------------------- #


def _load_price_panel(
    db: Session, start: date, end: date
) -> tuple[pd.DataFrame, dict[int, dict]]:
    """
    Build a wide price table: rows = every calendar day, columns = company_id,
    cells = that day's close. We forward-fill so a lookup on a weekend/holiday
    returns the most recent prior trading day's price ("nearest prior" rule).

    Returns (close_panel, company_meta) where company_meta maps
    company_id -> {"symbol", "name", "sector"}.
    """
    # Pull a little history before `start` so the very first rebalance has a
    # price to forward-fill from.
    buffer_start = start - timedelta(days=10)

    rows = (
        db.query(
            StockPrice.company_id,
            StockPrice.date,
            StockPrice.close,
        )
        .filter(StockPrice.date >= buffer_start, StockPrice.date <= end)
        .all()
    )
    if not rows:
        raise ValueError(
            "No price data found in the requested date range. Seed the DB first."
        )

    prices = pd.DataFrame(rows, columns=["company_id", "date", "close"])
    prices["date"] = pd.to_datetime(prices["date"])

    # Pivot to wide: one column per company, one row per date.
    close_panel = prices.pivot_table(
        index="date", columns="company_id", values="close"
    ).sort_index()

    # Reindex to a continuous daily calendar and forward-fill the last known price.
    full_index = pd.date_range(close_panel.index.min(), close_panel.index.max(), freq="D")
    close_panel = close_panel.reindex(full_index).ffill()

    companies = db.query(Company).all()
    company_meta = {
        c.id: {"symbol": c.symbol, "name": c.name, "sector": c.sector}
        for c in companies
    }
    return close_panel, company_meta


def _load_fundamentals(db: Session) -> pd.DataFrame:
    """Load all fundamental rows into a DataFrame for fast point-in-time filtering."""
    rows = db.query(FundamentalData).all()
    records = []
    for r in rows:
        records.append(
            {
                "company_id": r.company_id,
                "report_date": pd.Timestamp(r.report_date),
                "available_date": pd.Timestamp(r.available_date),
                "market_cap": r.market_cap,
                "roce": r.roce,
                "roe": r.roe,
                "pe": r.pe,
                "pat": r.pat,
                "revenue": r.revenue,
                "eps": r.eps,
                "debt_to_equity": r.debt_to_equity,
                "profit_margin": r.profit_margin,
                "pb": r.pb,
            }
        )
    return pd.DataFrame.from_records(records)


# --------------------------------------------------------------------------- #
# Step 3a — point-in-time fundamentals
# --------------------------------------------------------------------------- #


def _fundamentals_as_of(
    fundamentals: pd.DataFrame, as_of: pd.Timestamp
) -> pd.DataFrame:
    """
    For a given rebalance date, return ONE row per company: its most recent
    fundamentals that were already PUBLIC (available_date <= as_of).

    THIS FUNCTION IS THE NO-LOOKAHEAD GUARANTEE. Anything with
    available_date > as_of is invisible — exactly as it would have been in real life.
    """
    if fundamentals.empty:
        return fundamentals

    visible = fundamentals[fundamentals["available_date"] <= as_of]
    if visible.empty:
        return visible

    # Keep the latest report_date per company among the visible rows.
    visible = visible.sort_values("report_date")
    latest = visible.groupby("company_id", as_index=False).last()
    return latest


# --------------------------------------------------------------------------- #
# Step 3b/3c/3d — filter, rank, select
# --------------------------------------------------------------------------- #


def _apply_filters(df: pd.DataFrame, filters: Filters) -> pd.DataFrame:
    """Drop companies that fail any hard screen. NaN values fail numeric screens."""
    out = df
    if filters.market_cap_min is not None:
        out = out[out["market_cap"] >= filters.market_cap_min]
    if filters.market_cap_max is not None:
        out = out[out["market_cap"] <= filters.market_cap_max]
    if filters.roce_min is not None:
        out = out[out["roce"] >= filters.roce_min]
    if filters.pat_positive:
        out = out[out["pat"] > 0]
    return out


def _rank_and_select(
    df: pd.DataFrame, ranking: list[RankRule], portfolio_size: int
) -> pd.DataFrame:
    """
    Composite ranking:
      - For each rule, rank companies (rank 1 = best for that metric).
      - Average the per-metric ranks into a composite score.
      - Sort ascending by composite (1 = overall best) and take the top N.

    EDGE CASE: if fewer than N companies qualify, we simply take what we have.
    """
    if df.empty:
        return df

    df = df.copy()
    rank_cols = []
    for i, rule in enumerate(ranking):
        if rule.metric not in df.columns:
            continue
        # order "desc" => bigger is better => rank descending so best gets rank 1.
        ascending = rule.order == "asc"
        col = f"_rank_{i}"
        # na_option="bottom" pushes missing metrics to the worst ranks.
        df[col] = df[rule.metric].rank(ascending=ascending, method="average", na_option="bottom")
        rank_cols.append(col)

    if not rank_cols:
        # No usable ranking metrics; keep input order.
        return df.head(portfolio_size)

    df["_composite"] = df[rank_cols].mean(axis=1)
    df = df.sort_values("_composite", ascending=True)
    return df.head(portfolio_size)


# --------------------------------------------------------------------------- #
# Step 3e — position weights
# --------------------------------------------------------------------------- #


def _assign_weights(df: pd.DataFrame, config: BacktestConfig) -> pd.Series:
    """
    Return a weight per company (index = company_id) summing to ~1.0.

    Falls back to equal weight whenever the chosen scheme can't be computed
    (e.g. all market caps missing), so a backtest never silently breaks.
    """
    n = len(df)
    if n == 0:
        return pd.Series(dtype=float)

    equal = pd.Series(1.0 / n, index=df["company_id"].values)

    if config.position_sizing == "equal":
        return equal

    if config.position_sizing == "market_cap":
        mcap = pd.Series(df["market_cap"].values, index=df["company_id"].values)
        total = mcap.fillna(0).sum()
        if total <= 0:
            return equal
        return (mcap.fillna(0) / total)

    if config.position_sizing == "metric":
        metric = config.sizing_metric or "market_cap"
        if metric not in df.columns:
            return equal
        vals = pd.Series(df[metric].values, index=df["company_id"].values)
        # Clip negatives to 0 — you can't take a negative position weight here.
        vals = vals.fillna(0).clip(lower=0)
        total = vals.sum()
        if total <= 0:
            return equal
        return vals / total

    return equal


# --------------------------------------------------------------------------- #
# Price helper — nearest prior trading day
# --------------------------------------------------------------------------- #


def _price_on(close_panel: pd.DataFrame, company_id: int, ts: pd.Timestamp) -> Optional[float]:
    """Close price for a company on `ts` (panel is already forward-filled)."""
    if company_id not in close_panel.columns:
        return None
    ts = min(ts, close_panel.index[-1])
    if ts < close_panel.index[0]:
        return None
    val = close_panel[company_id].asof(ts)  # last valid value at or before ts
    if pd.isna(val):
        return None
    return float(val)


# --------------------------------------------------------------------------- #
# The main loop
# --------------------------------------------------------------------------- #


def run_backtest(db: Session, config: BacktestConfig) -> dict:
    """Run the full simulation and return a JSON-serializable results dict."""

    close_panel, company_meta = _load_price_panel(db, config.start_date, config.end_date)
    fundamentals = _load_fundamentals(db)

    rebalance_dates = generate_rebalance_dates(
        config.start_date, config.end_date, config.rebalance_frequency
    )
    # Clamp rebalance dates to the range we actually have prices for.
    panel_end = close_panel.index[-1]
    end_ts = min(pd.Timestamp(config.end_date), panel_end)

    capital = float(config.initial_capital)
    equity_records: list[tuple[pd.Timestamp, float]] = []
    portfolio_logs: list[dict] = []
    # Every individual holding's period result, for overall winners/losers.
    holding_results: list[dict] = []

    for i, rb_date in enumerate(rebalance_dates):
        # Hold window is [rb_date, next_rb_date). The last period runs to end_ts.
        next_rb = rebalance_dates[i + 1] if i + 1 < len(rebalance_dates) else end_ts + timedelta(days=1)
        period_end = min(next_rb, end_ts + timedelta(days=1))
        if rb_date > end_ts:
            break

        # --- 3a: point-in-time fundamentals (NO LOOKAHEAD) ---
        snap = _fundamentals_as_of(fundamentals, rb_date)

        # EDGE CASE: no fundamentals public yet at this early date -> skip, but
        # still carry the equity curve flat so the timeline stays continuous.
        if snap.empty:
            _append_flat(equity_records, close_panel, rb_date, period_end, capital)
            continue

        # --- 3b: filters ---
        survivors = _apply_filters(snap, config.filters)
        if survivors.empty:
            _append_flat(equity_records, close_panel, rb_date, period_end, capital)
            continue

        # --- 3c/3d: rank + select top N ---
        selected = _rank_and_select(survivors, config.ranking, config.portfolio_size)

        # --- 3e: weights ---
        weights = _assign_weights(selected, config)

        # --- 3f: BUY at rb_date close (nearest prior trading day) ---
        holdings = []  # list of dicts: company_id, symbol, weight, shares, entry_price
        invested = 0.0
        for _, row in selected.iterrows():
            cid = int(row["company_id"])
            price = _price_on(close_panel, cid, rb_date)
            w = float(weights.get(cid, 0.0))
            if price is None or price <= 0 or w <= 0:
                continue  # no price -> can't buy this name this period
            shares = (capital * w) / price
            invested += shares * price
            holdings.append(
                {
                    "company_id": cid,
                    "symbol": company_meta.get(cid, {}).get("symbol", str(cid)),
                    "name": company_meta.get(cid, {}).get("name"),
                    "weight": round(w, 4),
                    "shares": shares,
                    "entry_price": round(price, 2),
                }
            )

        if not holdings:
            _append_flat(equity_records, close_panel, rb_date, period_end, capital)
            continue

        # Any capital we couldn't deploy (missing prices) is held as cash.
        cash = capital - invested

        # --- 3g: HOLD — value the portfolio every trading day in the window ---
        window_days = close_panel.index[
            (close_panel.index >= rb_date) & (close_panel.index < period_end)
        ]
        period_start_value = None
        period_end_value = capital
        for day in window_days:
            value = cash
            for h in holdings:
                p = _price_on(close_panel, h["company_id"], day)
                if p is not None:
                    value += h["shares"] * p
            equity_records.append((day, value))
            if period_start_value is None:
                period_start_value = value
            period_end_value = value

        if period_start_value is None:
            # No trading days in this window (shouldn't normally happen).
            _append_flat(equity_records, close_panel, rb_date, period_end, capital)
            continue

        # --- 3h: COMPOUND — next period starts with this period's ending value ---
        # Record per-holding period returns (entry -> exit price) for reporting.
        exit_ts = window_days[-1]
        period_holdings_log = []
        for h in holdings:
            exit_price = _price_on(close_panel, h["company_id"], exit_ts)
            ret = None
            if exit_price is not None and h["entry_price"]:
                ret = exit_price / h["entry_price"] - 1.0
            period_holdings_log.append(
                {
                    "symbol": h["symbol"],
                    "name": h["name"],
                    "weight": h["weight"],
                    "entry_price": h["entry_price"],
                    "exit_price": round(exit_price, 2) if exit_price else None,
                    "return": round(ret, 4) if ret is not None else None,
                }
            )
            if ret is not None:
                holding_results.append(
                    {
                        "symbol": h["symbol"],
                        "name": h["name"],
                        "period": rb_date.date().isoformat(),
                        "return": round(ret, 4),
                    }
                )

        # Sort this period's names by return for the per-period winners/losers.
        ranked_period = sorted(
            [h for h in period_holdings_log if h["return"] is not None],
            key=lambda x: x["return"],
            reverse=True,
        )

        portfolio_logs.append(
            {
                "rebalance_date": rb_date.date().isoformat(),
                "num_holdings": len(holdings),
                "start_value": round(period_start_value, 2),
                "end_value": round(period_end_value, 2),
                "period_return": round(period_end_value / period_start_value - 1.0, 4),
                "holdings": period_holdings_log,
                "top_winners": ranked_period[:3],
                "top_losers": ranked_period[-3:][::-1] if ranked_period else [],
            }
        )

        capital = period_end_value  # compounding step

    # --- 4: continuous daily equity curve ---
    if not equity_records:
        raise ValueError(
            "Backtest produced no equity points. Check your dates/filters and that the DB is seeded."
        )

    equity = pd.Series(
        data=[v for _, v in equity_records],
        index=pd.DatetimeIndex([d for d, _ in equity_records]),
    ).sort_index()
    # Collapse any duplicate timestamps (boundary days) keeping the last value.
    equity = equity[~equity.index.duplicated(keep="last")]

    # --- 5: metrics ---
    all_metrics = metrics.compute_all_metrics(equity)
    dd_series = all_metrics.pop("drawdown_series")

    # --- 6: assemble response ---
    equity_curve = [
        {"date": ts.date().isoformat(), "value": round(float(v), 2)}
        for ts, v in equity.items()
    ]
    drawdown_curve = [
        {"date": ts.date().isoformat(), "value": round(float(v), 4)}
        for ts, v in dd_series.items()
    ]

    # Overall winners/losers across every holding period.
    winners = sorted(holding_results, key=lambda x: x["return"], reverse=True)[:5]
    losers = sorted(holding_results, key=lambda x: x["return"])[:5]

    return {
        "equity_curve": equity_curve,
        "drawdown_curve": drawdown_curve,
        "metrics": all_metrics,
        "portfolio_logs": portfolio_logs,
        "winners": winners,
        "losers": losers,
    }


def _append_flat(
    equity_records: list,
    close_panel: pd.DataFrame,
    rb_date: pd.Timestamp,
    period_end: pd.Timestamp,
    capital: float,
) -> None:
    """
    When a rebalance has nothing to invest in (no data / no survivors), hold cash
    flat across the window so the equity curve stays continuous in time.
    """
    window_days = close_panel.index[
        (close_panel.index >= rb_date) & (close_panel.index < period_end)
    ]
    for day in window_days:
        equity_records.append((day, capital))


# --------------------------------------------------------------------------- #
# Standalone test: `python -m app.backtest`
# --------------------------------------------------------------------------- #

if __name__ == "__main__":
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        cfg = BacktestConfig(
            start_date=date(2021, 1, 1),
            end_date=date(2024, 1, 1),
            rebalance_frequency="quarterly",
            portfolio_size=15,
            position_sizing="equal",
            filters=Filters(roce_min=0, pat_positive=True),
            ranking=[RankRule("roce", "desc"), RankRule("pe", "asc")],
            initial_capital=1_000_000.0,
        )
        result = run_backtest(db, cfg)
        print("Metrics:", result["metrics"])
        print("Rebalances:", len(result["portfolio_logs"]))
        print("Equity points:", len(result["equity_curve"]))
        if result["winners"]:
            print("Top winner:", result["winners"][0])
    finally:
        db.close()
