"""PostgreSQL access: schema init + pooled connections (psycopg3)."""
from __future__ import annotations

import os
from contextlib import contextmanager

import psycopg
from psycopg_pool import ConnectionPool

DSN = os.environ.get(
    "REBALANCE_DSN",
    "postgresql://rebalance:rebalance@127.0.0.1:5433/rebalance?connect_timeout=5",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS instruments (
    ticker TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    sector TEXT NOT NULL DEFAULT '',
    in_sp500 BOOLEAN NOT NULL DEFAULT FALSE,
    cik TEXT NOT NULL DEFAULT '',
    price_usd DOUBLE PRECISION,
    shares_outstanding BIGINT,
    shares_as_of DATE,
    free_float_pct DOUBLE PRECISION,
    adv_30d_shares BIGINT,
    total_market_cap_bn DOUBLE PRECISION,
    ttm_net_income_positive BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS daily_bars (
    ticker TEXT NOT NULL REFERENCES instruments(ticker) ON DELETE CASCADE,
    trade_date DATE NOT NULL,
    close_usd DOUBLE PRECISION NOT NULL CHECK (close_usd > 0),
    volume BIGINT NOT NULL CHECK (volume >= 0),
    PRIMARY KEY (ticker, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_daily_bars_date ON daily_bars(trade_date DESC);

CREATE TABLE IF NOT EXISTS rebalance_events (
    id SERIAL PRIMARY KEY,
    index_name TEXT NOT NULL,
    ticker TEXT NOT NULL,
    company_name TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('ADD', 'DELETE')),
    announce_date DATE,
    effective_date DATE NOT NULL,
    est_passive_days_adv DOUBLE PRECISION,  -- nullable: never invent flow numbers
    drift_series JSONB NOT NULL,
    UNIQUE (index_name, ticker, effective_date)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id UUID PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL,
    source TEXT NOT NULL,
    rows_upserted INTEGER NOT NULL,
    qc_passed INTEGER NOT NULL,
    qc_flagged INTEGER NOT NULL,
    qc_notes JSONB NOT NULL,
    duration_ms DOUBLE PRECISION NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok', 'warn', 'error'))
);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_started ON pipeline_runs(started_at DESC);
"""

_pool: ConnectionPool | None = None


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(DSN, min_size=1, max_size=4, open=True)
    return _pool


@contextmanager
def conn():
    with pool().connection() as c:
        yield c


def init_schema() -> None:
    with conn() as c:
        c.execute(SCHEMA)
        c.commit()
