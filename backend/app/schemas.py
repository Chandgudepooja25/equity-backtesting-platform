"""
schemas.py
==========
Pydantic models = the typed "contract" between the frontend and backend.

FastAPI uses these to (a) validate/parse incoming JSON request bodies and
(b) document + serialize responses. They mirror the dataclasses in backtest.py;
routes.py converts a validated BacktestRequest into a BacktestConfig.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field


# ----------------------------- Request side ------------------------------- #


class FiltersSchema(BaseModel):
    market_cap_min: Optional[float] = None
    market_cap_max: Optional[float] = None
    roce_min: Optional[float] = None
    pat_positive: bool = False


class RankRuleSchema(BaseModel):
    metric: str
    order: Literal["asc", "desc"] = "desc"


class BacktestRequest(BaseModel):
    start_date: date
    end_date: date
    rebalance_frequency: Literal["monthly", "quarterly", "yearly"] = "monthly"
    portfolio_size: int = Field(default=20, ge=1, le=200)
    position_sizing: Literal["equal", "market_cap", "metric"] = "equal"
    sizing_metric: Optional[str] = None
    filters: FiltersSchema = Field(default_factory=FiltersSchema)
    ranking: list[RankRuleSchema] = Field(
        default_factory=lambda: [RankRuleSchema(metric="roce", order="desc")]
    )
    initial_capital: float = Field(default=1_000_000.0, gt=0)


# ----------------------------- Response side ------------------------------ #


class CompanyOut(BaseModel):
    id: int
    symbol: str
    name: Optional[str] = None
    sector: Optional[str] = None

    # Allow building this model directly from a SQLAlchemy ORM object.
    model_config = {"from_attributes": True}


class PointOut(BaseModel):
    date: str
    value: float


class MetricsOut(BaseModel):
    total_return: float
    cagr: float
    volatility: float
    sharpe: float
    max_drawdown: float


class HoldingOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    weight: float
    entry_price: Optional[float] = None
    exit_price: Optional[float] = None
    return_: Optional[float] = Field(default=None, alias="return")

    model_config = {"populate_by_name": True}


class PortfolioLogOut(BaseModel):
    rebalance_date: str
    num_holdings: int
    start_value: float
    end_value: float
    period_return: float
    holdings: list[dict]
    top_winners: list[dict]
    top_losers: list[dict]


class BacktestResponse(BaseModel):
    equity_curve: list[PointOut]
    drawdown_curve: list[PointOut]
    metrics: MetricsOut
    portfolio_logs: list[PortfolioLogOut]
    winners: list[dict]
    losers: list[dict]
