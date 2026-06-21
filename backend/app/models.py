"""
models.py
---------
The database schema, expressed as SQLAlchemy ORM classes. Each class = one table.

Three tables:
  1. Company          - one row per listed company (the "master" list).
  2. StockPrice       - daily OHLCV bars, many rows per company.
  3. FundamentalData  - point-in-time financial metrics, one row per company
                        per reporting period.

THE MOST IMPORTANT IDEA HERE: `available_date` on FundamentalData.
  A company's results for, say, Mar-2023 are NOT public on 31-Mar-2023. They are
  filed/announced weeks or months later. If a backtest on 01-Apr-2023 were allowed
  to "see" those numbers, it would be cheating — using information that did not
  exist yet. That is called LOOKAHEAD BIAS and it makes backtests look amazing and
  perform terribly in real life.

  So we store TWO dates:
    - report_date    : the period the data belongs to (e.g. quarter end).
    - available_date : when that data would realistically be public
                       (default = report_date + 90 days).

  At every rebalance we will ONLY query rows where available_date <= rebalance_date.
  That single rule is our no-lookahead guarantee.
"""

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


class Company(Base):
    """The master list of companies we can include in a backtest."""

    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Yahoo-style ticker, e.g. "RELIANCE.NS". Unique + indexed so symbol lookups
    # (very common during ingestion) are fast and can't be duplicated.
    symbol = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=True)
    sector = Column(String(128), nullable=True)

    # Convenience back-references. cascade deletes children if a company is removed.
    prices = relationship(
        "StockPrice", back_populates="company", cascade="all, delete-orphan"
    )
    fundamentals = relationship(
        "FundamentalData", back_populates="company", cascade="all, delete-orphan"
    )


class StockPrice(Base):
    """One daily OHLCV bar for one company."""

    __tablename__ = "stock_prices"
    __table_args__ = (
        # A company can only have ONE row per date. Makes re-seeding idempotent.
        UniqueConstraint("company_id", "date", name="uq_price_company_date"),
        # Composite index: nearly every query is "this company, around this date".
        Index("ix_price_company_date", "company_id", "date"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(
        Integer, ForeignKey("companies.id"), nullable=False, index=True
    )
    date = Column(Date, nullable=False, index=True)

    open = Column(Float, nullable=True)
    high = Column(Float, nullable=True)
    low = Column(Float, nullable=True)
    close = Column(Float, nullable=True)
    volume = Column(BigInteger, nullable=True)

    company = relationship("Company", back_populates="prices")


class FundamentalData(Base):
    """
    Point-in-time financial metrics for one company for one reporting period.

    Designed so the backtest can ask: "as of <rebalance_date>, what was the most
    recent fundamental data this company had ALREADY published?"
    """

    __tablename__ = "fundamental_data"
    __table_args__ = (
        # One row per company per reporting period -> safe to re-seed.
        UniqueConstraint(
            "company_id", "report_date", name="uq_fund_company_report"
        ),
        # The critical index for rebalance-time queries: we filter by company and
        # by available_date <= rebalance_date, then sort by report_date desc.
        Index(
            "ix_fund_company_available_report",
            "company_id",
            "available_date",
            "report_date",
        ),
        # Helps global "what's available as of date X" style scans.
        Index("ix_fund_available_date", "available_date"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(
        Integer, ForeignKey("companies.id"), nullable=False, index=True
    )

    # The period the numbers describe (e.g. quarter/year end).
    report_date = Column(Date, nullable=False, index=True)
    # When those numbers became public knowledge (prevents lookahead bias).
    available_date = Column(Date, nullable=False, index=True)

    # --- Headline metrics (all nullable: yfinance data for Indian stocks is patchy) ---
    market_cap = Column(Float, nullable=True)   # shares outstanding * price
    roce = Column(Float, nullable=True)         # Return on Capital Employed, %
    roe = Column(Float, nullable=True)          # Return on Equity, %
    pe = Column(Float, nullable=True)           # Price / Earnings
    pat = Column(Float, nullable=True)          # Profit After Tax (Net Income)
    revenue = Column(Float, nullable=True)      # Total revenue / sales

    # --- A few more common ratios, all nullable so missing data never crashes us ---
    eps = Column(Float, nullable=True)            # Earnings per share
    debt_to_equity = Column(Float, nullable=True)
    profit_margin = Column(Float, nullable=True)  # net income / revenue, %
    pb = Column(Float, nullable=True)             # Price / Book

    company = relationship("Company", back_populates="fundamentals")
