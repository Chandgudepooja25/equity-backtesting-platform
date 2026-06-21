"""
main.py
=======
The FastAPI application entry point.

Responsibilities:
  1. Create the app and enable CORS so the Next.js frontend (localhost:3000) can
     call us from the browser.
  2. On startup, auto-create any missing tables (SQLAlchemy create_all). This is
     why backtest_db can start empty — we never create tables by hand.
  3. Mount all routes from routes.py.

Run it (from the backend/ folder):
    uvicorn app.main:app --reload --port 8000

Then open the interactive docs at http://localhost:8000/docs

Sample request to POST /backtest:
    curl -X POST http://localhost:8000/backtest \
      -H "Content-Type: application/json" \
      -d '{
            "start_date": "2021-01-01",
            "end_date": "2024-01-01",
            "rebalance_frequency": "quarterly",
            "portfolio_size": 15,
            "position_sizing": "equal",
            "filters": {"roce_min": 0, "pat_positive": true},
            "ranking": [{"metric": "roce", "order": "desc"},
                        {"metric": "pe", "order": "asc"}],
            "initial_capital": 1000000
          }'
"""

from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routes import router

# Importing models ensures all tables are registered on Base.metadata.
import app.models  # noqa: F401

load_dotenv()

app = FastAPI(
    title="Equity Backtesting Platform",
    description="Rules-based equity strategy backtester (FastAPI + MySQL + yfinance).",
    version="1.0.0",
)

# Allow the local Next.js dev server to call this API from the browser.
frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def create_tables_if_missing() -> None:
    """
    Create any tables that don't exist yet. Safe to run on every boot — existing
    tables are left untouched. This is the mechanism that fills an empty
    backtest_db automatically (no manual table creation needed).
    """
    Base.metadata.create_all(bind=engine)


@app.get("/")
def health():
    """Tiny health-check so you can confirm the server is up."""
    return {"status": "ok", "service": "backtesting-platform"}


app.include_router(router)
