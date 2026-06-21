# Equity Backtesting Platform

A full-stack platform to design **rules-based equity strategies** on Indian (NSE)
stocks and backtest them through history — with **point-in-time fundamentals** so
results are free of lookahead bias.

- **Backend:** Python 3 · FastAPI · SQLAlchemy · pandas/numpy · yfinance · MySQL
- **Frontend:** Next.js (App Router) · TypeScript · Tailwind CSS · Recharts

---

## Table of contents

1. [Architecture](#architecture)
2. [Tech stack](#tech-stack)
3. [Setup](#setup)
4. [How the backtest engine works](#how-the-backtest-engine-works)
5. [Data assumptions & limitations](#data-assumptions--limitations)
6. [API reference](#api-reference)
7. [Bonus features](#bonus-features)

---

## Architecture

```
┌──────────────────────┐     HTTP/JSON      ┌───────────────────────────┐
│  Next.js frontend     │  ───────────────▶  │   FastAPI backend          │
│  (dashboard, charts)  │  ◀───────────────  │   /companies /backtest ... │
└──────────────────────┘                     └─────────────┬─────────────┘
                                                            │ SQLAlchemy ORM
                                                            ▼
                                              ┌───────────────────────────┐
                                              │  MySQL  (backtest_db)      │
                                              │  companies                 │
                                              │  stock_prices (OHLCV)      │
                                              │  fundamental_data (PIT)    │
                                              └─────────────┬─────────────┘
                                                            ▲  seed
                                              ┌─────────────┴─────────────┐
                                              │  yfinance (Yahoo Finance)  │
                                              └───────────────────────────┘
```

Backend module map (`backend/app/`):

| File                | Responsibility                                             |
| ------------------- | ---------------------------------------------------------- |
| `database.py`       | SQLAlchemy engine, session, `get_db()` dependency          |
| `models.py`         | ORM tables (Company, StockPrice, FundamentalData)          |
| `data_ingestion.py` | Fetch + derive + store data from yfinance                  |
| `metrics.py`        | Pure performance metrics (CAGR, Sharpe, drawdown, …)       |
| `backtest.py`       | The backtest engine (the core)                             |
| `schemas.py`        | Pydantic request/response models                           |
| `routes.py`         | API endpoints                                              |
| `main.py`           | FastAPI app, CORS, auto-creates tables on startup          |
| `scripts/seed_data.py` | One-off, idempotent DB seeder                           |

---

## Tech stack

| Layer    | Choice                                          | Why |
| -------- | ----------------------------------------------- | --- |
| API      | FastAPI                                         | Async, typed, auto OpenAPI docs |
| ORM      | SQLAlchemy 2.0                                   | Clean models + auto table creation |
| DB       | MySQL (XAMPP)                                    | Assignment requirement |
| Driver   | PyMySQL                                          | Pure-python, no native build needed |
| Data     | yfinance                                         | Free historical prices + fundamentals |
| Compute  | pandas / numpy                                   | Vectorized equity-curve math |
| UI       | Next.js + Tailwind + Recharts                    | Modern, responsive dashboard |

---

## Setup

### 0. Prerequisites

- **XAMPP** running **MySQL** (user `root`, empty password, port `3306`).
- **Python 3.10+** and **Node 18+**.

### 1. Create the database

In **phpMyAdmin** (http://localhost/phpmyadmin):

1. Click **Databases**.
2. Create a database named **`backtest_db`** (collation `utf8mb4_general_ci`).
3. **Do not create any tables** — it's normal that it shows *“No tables found
   in database”*. The backend creates them automatically via SQLAlchemy on
   startup (and the seed script also ensures they exist).

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

The DB connection string lives in `backend/.env`:

```
DATABASE_URL=mysql+pymysql://root:@localhost:3306/backtest_db
FRONTEND_ORIGIN=http://localhost:3000
```

### 3. Seed the database (one time, ~2–5 min)

```bash
# from backend/  (so `scripts` resolves as a module)
python -m scripts.seed_data
```

This pulls ~100+ NSE companies' 5-year prices and derived fundamentals. It is
**idempotent** — safe to re-run; it skips rows that already exist and prints a
summary (companies loaded, price rows, fundamental rows, failures).

### 4. Run the backend

```bash
# from backend/
uvicorn app.main:app --reload --port 8000
```

- Health check: http://localhost:8000/
- Interactive docs: http://localhost:8000/docs

Sample request:

```bash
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
```

### 5. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. (Backend URL is set in `frontend/.env.local`.)

---

## How the backtest engine works

`backend/app/backtest.py`, step by step:

1. **Rebalance schedule** — generate dates from `start` to `end` at the chosen
   frequency (monthly / quarterly / yearly).
2. **At each rebalance date:**
   - **Point-in-time fundamentals** — load each company's *most recent* row where
     `available_date <= rebalance_date`. Anything not yet public is invisible.
     **This is the no-lookahead-bias guarantee.**
   - **Filters** — market-cap range, ROCE minimum, “PAT > 0”.
   - **Composite ranking** — rank survivors by each chosen metric (asc/desc),
     average the ranks, sort ascending (rank 1 = best).
   - **Select** the top `N` (`portfolio_size`).
   - **Weights** — `equal`, `market_cap`, or `metric` weighted.
   - **Buy** at that day's close (nearest prior trading day if needed):
     `shares = capital * weight / price`.
   - **Hold** until the next rebalance, valuing the portfolio every trading day
     to build the equity curve.
   - **Compound** — next period's capital = this period's ending value.
3. Stitch a continuous **daily equity curve** and compute all metrics.
4. Return equity curve, drawdown curve, metrics, per-rebalance logs, and overall
   winners/losers.

**Metrics** (`metrics.py`, all pure functions): total return, CAGR (365.25-day
years), annualized volatility (×√252), Sharpe ratio, and max drawdown / drawdown
series.

**Edge cases handled:** fewer than `N` qualifying stocks, missing price on the
exact rebalance date (nearest prior day), and companies with no fundamentals yet
at early rebalance dates (excluded; capital held flat so the timeline stays
continuous).

---

## Data assumptions & limitations

> These are documented in detail at the top of `data_ingestion.py`.

- **Source:** yfinance scrapes Yahoo Finance — free but **unofficial**, and
  fundamentals coverage for Indian stocks is **incomplete/inconsistent**.
- **Derived metrics:**
  - `market_cap = shares_outstanding × close_at_report_date` (fallback `info.marketCap`)
  - `roce = EBIT / (Total Assets − Current Liabilities) × 100`
  - `roe = Net Income / Shareholder Equity × 100`
  - `pat = Net Income`, `revenue = Total Revenue`
  - `pe = price / EPS` (fallback `info.trailingPE`)
- **Point-in-time:** yfinance gives statement *period-end* dates, not filing
  dates. We approximate publication conservatively as
  `available_date = report_date + 90 days`.
- **Missing data:** stored as `NULL` (never fabricated). One company failing
  during ingestion is logged and skipped — it never aborts the run.

---

## API reference

| Method | Path                          | Description |
| ------ | ----------------------------- | ----------- |
| GET    | `/`                           | Health check |
| GET    | `/companies`                  | List stored companies |
| GET    | `/metrics-options`            | Metric names usable in filters/ranking/sizing |
| POST   | `/backtest`                   | Run a backtest, return full results JSON |
| POST   | `/backtest/export?format=csv\|excel` | Download portfolio logs as a file |
| GET    | `/benchmark?start=&end=&initial_capital=` | Nifty 50 (^NSEI) curve, normalized |

---

## Bonus features

- **Nifty 50 benchmark overlay** on the equity chart for comparison.
- **CSV + Excel export** of per-rebalance portfolio logs.
- **Composite multi-metric ranking** builder in the UI.
- **Expandable rebalance log** showing each period's holdings and weights.
- **Interactive drawdown chart** (red-filled area) and KPI cards.
```
