"""
metrics.py
----------
Pure performance-metric functions. "Pure" means:
  - input is just a pandas Series/DataFrame (no database, no global state),
  - same input always gives same output,
  - easy to unit-test and easy to explain in an interview.

Every function operates on an "equity curve": a pandas Series of the portfolio's
total value, indexed by date, sampled once per trading day. Example:

    2020-01-01    1_000_000
    2020-01-02    1_004_300
    ...

From that single series we can derive every headline metric.

Annualization convention: we use 252 trading days per year (the standard count
of NSE/US trading days), and 365.25 calendar days per year for CAGR.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Number of trading days in a year — the industry-standard annualization factor.
TRADING_DAYS = 252


def total_return(equity: pd.Series) -> float:
    """Simple cumulative return: final / initial - 1."""
    if len(equity) < 2:
        return 0.0
    return float(equity.iloc[-1] / equity.iloc[0] - 1.0)


def cagr(equity: pd.Series) -> float:
    """
    Compound Annual Growth Rate.

        CAGR = (final / initial) ** (1 / years) - 1
        years = (last_date - first_date) in days / 365.25

    It answers "what constant yearly return would turn the start value into the
    end value?" — the fairest single number to compare strategies of different
    lengths.
    """
    if len(equity) < 2:
        return 0.0
    start_val = equity.iloc[0]
    end_val = equity.iloc[-1]
    if start_val <= 0:
        return 0.0
    days = (equity.index[-1] - equity.index[0]).days
    years = days / 365.25
    if years <= 0:
        return 0.0
    return float((end_val / start_val) ** (1.0 / years) - 1.0)


def daily_returns(equity: pd.Series) -> pd.Series:
    """Day-over-day percentage change. First value is NaN, so we drop it."""
    return equity.pct_change().dropna()


def volatility(equity: pd.Series) -> float:
    """
    Annualized volatility = standard deviation of daily returns * sqrt(252).

    Multiplying by sqrt(252) scales the daily figure up to a yearly one
    (variance grows linearly with time, so std grows with the square root).
    """
    rets = daily_returns(equity)
    if len(rets) < 2:
        return 0.0
    return float(rets.std(ddof=1) * np.sqrt(TRADING_DAYS))


def sharpe_ratio(equity: pd.Series, risk_free_rate: float = 0.0) -> float:
    """
    Annualized Sharpe ratio = (annualized excess return) / (annualized volatility).

        numerator   = mean(daily_returns) * 252 - risk_free_rate
        denominator = volatility(equity)            (already annualized)

    ASSUMPTION: risk_free_rate is an *annual* rate (default 0.0 for simplicity).
    Sharpe measures return earned per unit of risk taken — higher is better.
    """
    rets = daily_returns(equity)
    vol = volatility(equity)
    if len(rets) < 2 or vol == 0:
        return 0.0
    annualized_return = rets.mean() * TRADING_DAYS
    return float((annualized_return - risk_free_rate) / vol)


def drawdown_series(equity: pd.Series) -> pd.Series:
    """
    Full drawdown curve, used for the chart.

        drawdown_t = equity_t / running_max_t - 1

    `running_max` is the highest equity value seen up to time t (cummax). The
    drawdown is how far below that peak we currently are, as a negative fraction.
    """
    running_max = equity.cummax()
    return equity / running_max - 1.0


def max_drawdown(equity: pd.Series) -> float:
    """
    Worst peak-to-trough decline (a negative number, e.g. -0.32 = -32%).

    This is the single scariest number for an investor: the largest loss you
    would have stomached if you bought at the worst possible peak.
    """
    if len(equity) < 2:
        return 0.0
    return float(drawdown_series(equity).min())


def compute_all_metrics(equity: pd.Series) -> dict:
    """
    Convenience aggregator the backtest engine calls once at the end.

    Returns a dict of rounded scalar metrics (nice for JSON/UI) PLUS the full
    drawdown series (needed to draw the drawdown chart).
    """
    # Make sure the index is sorted by date and is a real DatetimeIndex.
    equity = equity.sort_index()

    dd = drawdown_series(equity)

    return {
        # Fractions rounded to 4 dp (the frontend can format as % later).
        "total_return": round(total_return(equity), 4),
        "cagr": round(cagr(equity), 4),
        "volatility": round(volatility(equity), 4),
        "sharpe": round(sharpe_ratio(equity), 4),
        "max_drawdown": round(max_drawdown(equity), 4),
        # Full series kept separate (not rounded into the scalar block).
        "drawdown_series": dd,
    }
