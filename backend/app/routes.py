"""
routes.py
=========
All HTTP endpoints live here, grouped on a single APIRouter that main.py mounts.

Endpoints:
  GET  /companies                 list stored companies (frontend dropdown / sanity check)
  GET  /metrics-options           metric names usable in filters/ranking/sizing
  POST /backtest                  run a backtest, return full results JSON
  POST /backtest/export           download portfolio logs as CSV or Excel
  GET  /benchmark                 Nifty 50 (^NSEI) curve normalized to initial_capital
"""

from __future__ import annotations

import io
from datetime import date

import pandas as pd
import yfinance as yf
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import backtest as engine
from app.backtest import BacktestConfig, Filters, RankRule, NUMERIC_METRICS
from app.database import get_db
from app.models import Company
from app.schemas import BacktestRequest, CompanyOut

router = APIRouter()


def _request_to_config(req: BacktestRequest) -> BacktestConfig:
    """Translate the validated API request into the engine's dataclass config."""
    return BacktestConfig(
        start_date=req.start_date,
        end_date=req.end_date,
        rebalance_frequency=req.rebalance_frequency,
        portfolio_size=req.portfolio_size,
        position_sizing=req.position_sizing,
        sizing_metric=req.sizing_metric,
        filters=Filters(
            market_cap_min=req.filters.market_cap_min,
            market_cap_max=req.filters.market_cap_max,
            roce_min=req.filters.roce_min,
            pat_positive=req.filters.pat_positive,
        ),
        ranking=[RankRule(metric=r.metric, order=r.order) for r in req.ranking],
        initial_capital=req.initial_capital,
    )


@router.get("/companies", response_model=list[CompanyOut])
def list_companies(db: Session = Depends(get_db)):
    """Return every company we've stored (sorted by symbol)."""
    return db.query(Company).order_by(Company.symbol).all()


@router.get("/metrics-options")
def metrics_options():
    """The metric names the UI can offer for filters, ranking and sizing."""
    return {"metrics": NUMERIC_METRICS}


@router.post("/backtest")
def run_backtest(req: BacktestRequest, db: Session = Depends(get_db)):
    """Run a backtest and return the full results dict (equity, metrics, logs...)."""
    config = _request_to_config(req)
    try:
        return engine.run_backtest(db, config)
    except ValueError as exc:
        # Expected, user-facing problems (e.g. DB not seeded, bad date range).
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/backtest/export")
def export_backtest(
    req: BacktestRequest,
    format: str = Query("csv", pattern="^(csv|excel)$"),
    db: Session = Depends(get_db),
):
    """
    Run the backtest, then return its per-rebalance portfolio logs as a
    downloadable CSV or Excel file (one row per holding per rebalance).
    """
    config = _request_to_config(req)
    try:
        result = engine.run_backtest(db, config)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Flatten logs -> one row per holding per rebalance for a readable export.
    rows = []
    for log in result["portfolio_logs"]:
        for h in log["holdings"]:
            rows.append(
                {
                    "rebalance_date": log["rebalance_date"],
                    "symbol": h["symbol"],
                    "name": h.get("name"),
                    "weight": h["weight"],
                    "entry_price": h["entry_price"],
                    "exit_price": h["exit_price"],
                    "holding_return": h["return"],
                    "period_return": log["period_return"],
                    "period_start_value": log["start_value"],
                    "period_end_value": log["end_value"],
                }
            )
    df = pd.DataFrame(rows)

    if format == "csv":
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        data = buf.getvalue().encode("utf-8")
        return StreamingResponse(
            io.BytesIO(data),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=backtest_logs.csv"},
        )

    # Excel
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Portfolio Logs")
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=backtest_logs.xlsx"},
    )


@router.get("/benchmark")
def benchmark(
    start: date = Query(...),
    end: date = Query(...),
    initial_capital: float = Query(1_000_000.0, gt=0),
):
    """
    BONUS: fetch the Nifty 50 index (^NSEI) over the range and normalize it so it
    starts at `initial_capital`. This lets the frontend overlay "the market" on
    the strategy's equity curve for an apples-to-apples comparison.
    """
    try:
        data = yf.Ticker("^NSEI").history(start=start, end=end, interval="1d", auto_adjust=False)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Could not fetch benchmark: {exc}")

    if data is None or data.empty:
        raise HTTPException(status_code=404, detail="No benchmark data for that range.")

    closes = data["Close"].dropna()
    if closes.empty:
        raise HTTPException(status_code=404, detail="No benchmark closes for that range.")

    base = float(closes.iloc[0])
    curve = [
        {
            "date": pd.Timestamp(ts).date().isoformat(),
            "value": round(float(price) / base * initial_capital, 2),
        }
        for ts, price in closes.items()
    ]
    return {"benchmark": "^NSEI (Nifty 50)", "curve": curve}
