"""
data_ingestion.py
=================
Fetches market + fundamental data from Yahoo Finance (yfinance) and stores it in
our database. Called by scripts/seed_data.py.

=============================================================================
DATA ASSUMPTIONS & LIMITATIONS  (read this — it's interview/submission material)
=============================================================================
1. SOURCE: yfinance scrapes Yahoo Finance. It is free but UNOFFICIAL and the
   fundamentals coverage for Indian (NSE) stocks is INCOMPLETE and inconsistent.
   Some companies return empty financial statements.

2. WHAT WE DERIVE & HOW:
     market_cap     = shares_outstanding * close_at_report_date  (fallback: info["marketCap"])
     roce           = EBIT / (Total Assets - Current Liabilities) * 100
     roe            = Net Income / Shareholder Equity * 100
     pat            = Net Income
     revenue        = Total Revenue
     pe             = price / EPS  (or info["trailingPE"])
     eps            = Diluted EPS / info["trailingEps"]
     profit_margin  = Net Income / Revenue * 100
   Different yfinance versions/label the statement rows differently, so we look
   each field up by trying several known row labels (see _first_row()).

3. POINT-IN-TIME HANDLING: yfinance gives the PERIOD END date of each statement
   but NOT the publication date. Indian companies typically file within ~45-90
   days. We conservatively set:
        available_date = report_date + 90 days
   so the backtest never "sees" results before they were realistically public.

4. MISSING DATA POLICY: any metric we cannot compute is stored as NULL (None),
   never a fabricated number. One company failing does not stop the run.

5. PRICES: period="5y" daily OHLCV. Adjusted/raw close as yfinance returns it.
=============================================================================
"""

from __future__ import annotations

import math
from datetime import timedelta

import pandas as pd
import yfinance as yf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, FundamentalData, StockPrice

# Days added to a statement's period end to approximate when it became public.
PUBLICATION_LAG_DAYS = 90

# --------------------------------------------------------------------------- #
# 100+ liquid NSE symbols (large + mid cap). ".NS" = National Stock Exchange.
# --------------------------------------------------------------------------- #
NSE_SYMBOLS = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS",
    "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "KOTAKBANK.NS",
    "LT.NS", "AXISBANK.NS", "BAJFINANCE.NS", "ASIANPAINT.NS", "MARUTI.NS",
    "HCLTECH.NS", "SUNPHARMA.NS", "TITAN.NS", "WIPRO.NS", "ULTRACEMCO.NS",
    "NESTLEIND.NS", "ONGC.NS", "NTPC.NS", "POWERGRID.NS", "TATAMOTORS.NS",
    "TATASTEEL.NS", "JSWSTEEL.NS", "ADANIENT.NS", "ADANIPORTS.NS", "COALINDIA.NS",
    "BAJAJFINSV.NS", "GRASIM.NS", "HINDALCO.NS", "BRITANNIA.NS", "DRREDDY.NS",
    "CIPLA.NS", "DIVISLAB.NS", "EICHERMOT.NS", "HEROMOTOCO.NS", "BAJAJ-AUTO.NS",
    "INDUSINDBK.NS", "TECHM.NS", "TATACONSUM.NS", "APOLLOHOSP.NS", "BPCL.NS",
    "IOC.NS", "HDFCLIFE.NS", "SBILIFE.NS", "ICICIPRULI.NS", "PIDILITIND.NS",
    "DABUR.NS", "GODREJCP.NS", "MARICO.NS", "COLPAL.NS", "BERGEPAINT.NS",
    "DMART.NS", "VEDL.NS", "AMBUJACEM.NS", "ACC.NS", "SHREECEM.NS",
    "SIEMENS.NS", "ABB.NS", "HAVELLS.NS", "BOSCHLTD.NS", "BEL.NS",
    "HAL.NS", "PFC.NS", "RECLTD.NS", "GAIL.NS", "TATAPOWER.NS",
    "ADANIPOWER.NS", "ADANIGREEN.NS", "DLF.NS", "GODREJPROP.NS", "OBEROIRLTY.NS",
    "MOTHERSON.NS", "BALKRISIND.NS", "MRF.NS", "ASHOKLEY.NS", "TVSMOTOR.NS",
    "BAJAJHLDNG.NS", "CHOLAFIN.NS", "MUTHOOTFIN.NS", "PEL.NS", "SRF.NS",
    "PIIND.NS", "AARTIIND.NS", "DEEPAKNTR.NS", "TATACHEM.NS", "UPL.NS",
    "LUPIN.NS", "AUROPHARMA.NS", "BIOCON.NS", "TORNTPHARM.NS", "ALKEM.NS",
    "ZYDUSLIFE.NS", "GLAND.NS", "LTIM.NS", "PERSISTENT.NS", "COFORGE.NS",
    "MPHASIS.NS", "OFSS.NS", "NAUKRI.NS", "PAGEIND.NS", "TRENT.NS",
    "VOLTAS.NS", "CROMPTON.NS", "DIXON.NS", "POLYCAB.NS", "ASTRAL.NS",
    "IDFCFIRSTB.NS", "BANDHANBNK.NS", "FEDERALBNK.NS", "PNB.NS", "BANKBARODA.NS",
    "CANBK.NS", "INDIGO.NS", "JUBLFOOD.NS", "NMDC.NS", "SAIL.NS",
]
# De-duplicate while preserving order.
NSE_SYMBOLS = list(dict.fromkeys(NSE_SYMBOLS))


# --------------------------------------------------------------------------- #
# Small helpers for digging values out of yfinance's messy DataFrames
# --------------------------------------------------------------------------- #


def _safe_float(x) -> float | None:
    """Convert to float, mapping NaN/inf/None to None (-> stored as SQL NULL)."""
    try:
        if x is None:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


def _first_row(df: pd.DataFrame, candidates: list[str], col) -> float | None:
    """
    yfinance labels statement rows differently across versions/companies.
    Try each candidate label and return the first match for the given period
    column. Returns None if nothing matches.
    """
    if df is None or df.empty or col is None:
        return None
    for label in candidates:
        if label in df.index:
            try:
                return _safe_float(df.loc[label, col])
            except Exception:
                continue
    return None


# --------------------------------------------------------------------------- #
# Company master
# --------------------------------------------------------------------------- #


def upsert_company(db: Session, symbol: str, info: dict) -> Company:
    """Insert the company if new, otherwise update its name/sector. Returns it."""
    company = db.execute(
        select(Company).where(Company.symbol == symbol)
    ).scalar_one_or_none()

    name = info.get("longName") or info.get("shortName") or symbol
    sector = info.get("sector")

    if company is None:
        company = Company(symbol=symbol, name=name, sector=sector)
        db.add(company)
        db.flush()  # assigns company.id without a full commit
    else:
        company.name = name or company.name
        company.sector = sector or company.sector
    return company


# --------------------------------------------------------------------------- #
# Prices
# --------------------------------------------------------------------------- #


def store_prices(db: Session, company: Company, hist: pd.DataFrame) -> int:
    """
    Bulk-insert daily OHLCV, skipping dates we already have (idempotent re-runs).
    Returns the number of NEW rows inserted.
    """
    if hist is None or hist.empty:
        return 0

    # Which dates do we already have for this company? (so re-runs don't dupe)
    existing = {
        d[0]
        for d in db.execute(
            select(StockPrice.date).where(StockPrice.company_id == company.id)
        ).all()
    }

    new_rows = []
    for ts, row in hist.iterrows():
        d = ts.date() if hasattr(ts, "date") else ts
        if d in existing:
            continue
        new_rows.append(
            StockPrice(
                company_id=company.id,
                date=d,
                open=_safe_float(row.get("Open")),
                high=_safe_float(row.get("High")),
                low=_safe_float(row.get("Low")),
                close=_safe_float(row.get("Close")),
                volume=int(row["Volume"]) if not pd.isna(row.get("Volume")) else None,
            )
        )

    if new_rows:
        db.bulk_save_objects(new_rows)
    return len(new_rows)


# --------------------------------------------------------------------------- #
# Fundamentals (the hard part)
# --------------------------------------------------------------------------- #


def _close_near(hist: pd.DataFrame, when) -> float | None:
    """Nearest prior close to a report date — used to estimate market cap."""
    if hist is None or hist.empty:
        return None
    idx = pd.to_datetime(hist.index)
    when = pd.Timestamp(when)
    prior = idx[idx <= when]
    if len(prior) == 0:
        return None
    return _safe_float(hist.loc[prior[-1], "Close"])


def build_fundamentals(
    ticker: yf.Ticker, info: dict, hist: pd.DataFrame
) -> list[dict]:
    """
    Derive one fundamentals record per reporting period from yfinance financials.

    We combine the annual income statement, balance sheet, and the .info snapshot.
    Any metric we can't compute is left as None.
    """
    records: list[dict] = []

    try:
        income = ticker.financials          # annual income statement (cols = period ends)
        balance = ticker.balance_sheet      # annual balance sheet
    except Exception:
        income, balance = None, None

    shares = _safe_float(info.get("sharesOutstanding"))

    # The columns (period-end dates) we have statements for.
    periods = []
    if income is not None and not income.empty:
        periods = list(income.columns)
    elif balance is not None and not balance.empty:
        periods = list(balance.columns)

    for period in periods:
        report_date = pd.Timestamp(period).date()

        # --- Income statement items (try several label variants) ---
        net_income = _first_row(
            income, ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"], period
        )
        revenue = _first_row(
            income, ["Total Revenue", "Operating Revenue", "Revenue"], period
        )
        ebit = _first_row(
            income, ["EBIT", "Operating Income", "Total Operating Income As Reported"], period
        )
        diluted_eps = _first_row(income, ["Diluted EPS", "Basic EPS"], period)

        # --- Balance sheet items ---
        total_assets = _first_row(balance, ["Total Assets"], period)
        current_liabilities = _first_row(
            balance, ["Current Liabilities", "Total Current Liabilities"], period
        )
        equity = _first_row(
            balance,
            ["Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"],
            period,
        )
        total_debt = _first_row(balance, ["Total Debt", "Net Debt"], period)

        # --- Derived ratios (guard every division) ---
        roce = None
        if ebit is not None and total_assets is not None and current_liabilities is not None:
            denom = total_assets - current_liabilities
            if denom and denom != 0:
                roce = ebit / denom * 100.0

        roe = None
        if net_income is not None and equity not in (None, 0):
            roe = net_income / equity * 100.0

        profit_margin = None
        if net_income is not None and revenue not in (None, 0):
            profit_margin = net_income / revenue * 100.0

        debt_to_equity = None
        if total_debt is not None and equity not in (None, 0):
            debt_to_equity = total_debt / equity

        # market cap ≈ shares * close near the report date (fallback to info)
        close_then = _close_near(hist, report_date)
        market_cap = None
        if shares is not None and close_then is not None:
            market_cap = shares * close_then
        if market_cap is None:
            market_cap = _safe_float(info.get("marketCap"))

        # EPS / PE: prefer statement EPS, fall back to info snapshot
        eps = diluted_eps if diluted_eps is not None else _safe_float(info.get("trailingEps"))
        pe = None
        if close_then is not None and eps not in (None, 0):
            pe = close_then / eps
        if pe is None:
            pe = _safe_float(info.get("trailingPE"))

        pb = _safe_float(info.get("priceToBook"))

        records.append(
            {
                "report_date": report_date,
                "available_date": report_date + timedelta(days=PUBLICATION_LAG_DAYS),
                "market_cap": _safe_float(market_cap),
                "roce": _safe_float(roce),
                "roe": _safe_float(roe),
                "pe": _safe_float(pe),
                "pat": _safe_float(net_income),
                "revenue": _safe_float(revenue),
                "eps": _safe_float(eps),
                "debt_to_equity": _safe_float(debt_to_equity),
                "profit_margin": _safe_float(profit_margin),
                "pb": pb,
            }
        )

    return records


def store_fundamentals(db: Session, company: Company, records: list[dict]) -> int:
    """Insert fundamentals, skipping (company, report_date) we already have."""
    if not records:
        return 0

    existing = {
        d[0]
        for d in db.execute(
            select(FundamentalData.report_date).where(
                FundamentalData.company_id == company.id
            )
        ).all()
    }

    inserted = 0
    for rec in records:
        if rec["report_date"] in existing:
            continue
        db.add(FundamentalData(company_id=company.id, **rec))
        inserted += 1
    return inserted


# --------------------------------------------------------------------------- #
# Orchestration for one company
# --------------------------------------------------------------------------- #


def ingest_company(db: Session, symbol: str) -> dict:
    """
    Fetch + store everything for one symbol. Returns a small stats dict.
    Wrapped by the caller in try/except so one bad symbol won't kill the run.
    """
    ticker = yf.Ticker(symbol)

    # .info can be flaky; tolerate failure.
    try:
        info = ticker.info or {}
    except Exception:
        info = {}

    hist = ticker.history(period="5y", interval="1d", auto_adjust=False)
    if hist is not None and not hist.empty:
        hist.index = pd.to_datetime(hist.index).tz_localize(None)

    company = upsert_company(db, symbol, info)
    n_prices = store_prices(db, company, hist)

    fund_records = build_fundamentals(ticker, info, hist)
    n_fund = store_fundamentals(db, company, fund_records)

    db.commit()  # commit per-company so partial progress survives a later failure
    return {"symbol": symbol, "prices": n_prices, "fundamentals": n_fund}
