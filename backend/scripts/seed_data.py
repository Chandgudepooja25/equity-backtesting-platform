"""
seed_data.py
============
One-off (re-runnable) script to populate backtest_db with ~100 NSE companies'
prices and fundamentals.

Run it from the `backend/` folder as a module so imports resolve:

    python -m scripts.seed_data

It is IDEMPOTENT: prices skip dates already stored and fundamentals skip
(company, report_date) pairs already stored, so running it twice will not
duplicate rows. Each company is wrapped in try/except — one failure is logged
and the run continues. A summary is printed at the end.
"""

from __future__ import annotations

import sys
import time

from app.database import Base, SessionLocal, engine
from app.data_ingestion import NSE_SYMBOLS, ingest_company

# Importing models registers them on Base.metadata so create_all knows the tables.
import app.models  # noqa: F401


def main() -> None:
    # Safety net: ensure tables exist before we insert (the API also does this).
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    total_prices = 0
    total_fund = 0
    loaded = 0
    failures: list[tuple[str, str]] = []

    print(f"Seeding {len(NSE_SYMBOLS)} symbols into backtest_db ...\n")

    for i, symbol in enumerate(NSE_SYMBOLS, start=1):
        try:
            stats = ingest_company(db, symbol)
            total_prices += stats["prices"]
            total_fund += stats["fundamentals"]
            loaded += 1
            print(
                f"[{i:>3}/{len(NSE_SYMBOLS)}] {symbol:<16} "
                f"prices +{stats['prices']:<5} fundamentals +{stats['fundamentals']}"
            )
        except Exception as exc:  # noqa: BLE001 - we want to keep going
            db.rollback()
            failures.append((symbol, str(exc)))
            print(f"[{i:>3}/{len(NSE_SYMBOLS)}] {symbol:<16} FAILED: {exc}")

        # Be polite to Yahoo's servers (avoid rate-limiting).
        time.sleep(0.4)

    db.close()

    # ---------------------- Summary ----------------------
    print("\n" + "=" * 60)
    print("SEED SUMMARY")
    print("=" * 60)
    print(f"Companies loaded : {loaded}/{len(NSE_SYMBOLS)}")
    print(f"New price rows   : {total_prices}")
    print(f"New fundamentals : {total_fund}")
    print(f"Failures         : {len(failures)}")
    if failures:
        print("\nFailed symbols (symbol -> reason):")
        for sym, reason in failures:
            print(f"  - {sym}: {reason}")
    print("=" * 60)

    if loaded == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
