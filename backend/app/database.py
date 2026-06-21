"""
database.py
-----------
The single place where we configure SQLAlchemy.

WHAT it gives the rest of the app:
  - `engine`       : the low-level connection pool to MySQL.
  - `SessionLocal` : a factory that hands out short-lived DB sessions.
  - `Base`         : the declarative base every ORM model inherits from.
  - `get_db()`     : a FastAPI dependency that opens a session per request
                     and guarantees it is closed afterwards.

WHY it is its own module:
  Keeping connection setup in one file means models, scripts, and API routes
  all share the exact same engine/session configuration. Nothing hardcodes the
  password — the connection string comes from the .env file.
"""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Load variables from backend/.env into the process environment.
load_dotenv()

# The full SQLAlchemy URL, e.g. mysql+pymysql://root:@localhost:3306/backtest_db
# We never write the password in code — it lives in .env.
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is not set. Create backend/.env with a DATABASE_URL line."
    )

# `engine` manages a pool of TCP connections to MySQL.
#   pool_pre_ping=True  -> checks a connection is still alive before using it,
#                          which avoids 'MySQL server has gone away' errors after idle time.
#   pool_recycle=3600   -> recycle connections hourly (MySQL drops idle ones).
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    future=True,
)

# A session is your "unit of work" with the DB. We disable autoflush/autocommit
# so we control exactly when changes are written (explicit commit()).
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    future=True,
)

# Every ORM model (Company, StockPrice, ...) subclasses this Base.
# `Base.metadata.create_all(engine)` then knows about all tables to create.
Base = declarative_base()


def get_db():
    """
    FastAPI dependency: yield a DB session, then always close it.

    Usage in a route:
        def endpoint(db: Session = Depends(get_db)): ...

    The try/finally pattern guarantees we never leak a connection even if the
    request handler raises an exception.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
