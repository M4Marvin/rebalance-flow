"""All SQL lives here. Thin functions; the only module that knows table shapes.

Write functions take an open connection so callers compose them in one
transaction. Read helpers open their own pooled connection.
"""
from __future__ import annotations

import json
from typing import Any

import psycopg

from .derive import QcNote, note_dicts

_INSTRUMENT_UPSERT = """
    INSERT INTO instruments (ticker, name, in_sp500, cik, price_usd,
        shares_outstanding, shares_as_of, free_float_pct,
        adv_30d_shares, total_market_cap_bn, ttm_net_income_positive)
    VALUES (%(ticker)s, %(name)s, %(in_sp500)s, %(cik)s, %(price_usd)s,
        %(shares_outstanding)s, %(shares_as_of)s, %(free_float_pct)s,
        %(adv_30d_shares)s, %(total_market_cap_bn)s, %(ttm_net_income_positive)s)
    ON CONFLICT (ticker) DO UPDATE SET
        name = EXCLUDED.name, in_sp500 = EXCLUDED.in_sp500,
        cik = EXCLUDED.cik, price_usd = EXCLUDED.price_usd,
        shares_outstanding = EXCLUDED.shares_outstanding,
        shares_as_of = EXCLUDED.shares_as_of,
        free_float_pct = EXCLUDED.free_float_pct,
        adv_30d_shares = EXCLUDED.adv_30d_shares,
        total_market_cap_bn = EXCLUDED.total_market_cap_bn,
        ttm_net_income_positive = EXCLUDED.ttm_net_income_positive,
        updated_at = NOW()
"""

_BAR_UPSERT = """
    INSERT INTO daily_bars (ticker, trade_date, close_usd, volume)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (ticker, trade_date) DO UPDATE
      SET close_usd = EXCLUDED.close_usd, volume = EXCLUDED.volume
"""

_EVENT_UPSERT = """
    INSERT INTO rebalance_events (index_name, ticker, company_name,
        action, announce_date, effective_date, est_passive_days_adv, drift_series)
    VALUES (%s, %s, %s, %s, %s, %s, NULL, %s)
    ON CONFLICT (index_name, ticker, effective_date) DO UPDATE
      SET drift_series = EXCLUDED.drift_series,
          announce_date = EXCLUDED.announce_date,
          company_name = EXCLUDED.company_name
"""


def upsert_instruments(c: psycopg.Connection, instruments: list[dict]) -> int:
    c.cursor().executemany(_INSTRUMENT_UPSERT, instruments)
    return len(instruments)


def upsert_bars(c: psycopg.Connection, ticker: str, bars: list[dict]) -> int:
    c.cursor().executemany(
        _BAR_UPSERT,
        [(ticker, b["trade_date"], b["close_usd"], b["volume"]) for b in bars],
    )
    return len(bars)


def clear_add_events(c: psycopg.Connection) -> int:
    """Delete all seed-derived S&P 500 ADD events so each run reconciles against
    current membership truth (the old hardcoded dict shipped wrong dates that
    otherwise linger forever)."""
    cur = c.execute("DELETE FROM rebalance_events WHERE index_name = 'S&P 500' AND action = 'ADD'")
    return cur.rowcount


def upsert_event(c: psycopg.Connection, *, ticker: str, company: str, action: str,
                 announce_date: str | None, effective_date: str, series: list[dict]) -> None:
    c.execute(_EVENT_UPSERT, ("S&P 500", ticker, company, action,
                              announce_date, effective_date, json.dumps(series)))


def record_run(c: psycopg.Connection, *, run_id: str, started_at, finished_at, source: str,
               instruments: int, bars: int, events: int,
               passed: list[QcNote], flagged: list[QcNote], duration_ms: float) -> None:
    status = "warn" if flagged else "ok"
    c.execute(
        """INSERT INTO pipeline_runs (run_id, started_at, finished_at, source,
               instruments_upserted, bars_upserted, events_upserted, rows_upserted,
               qc_passed, qc_flagged, qc_notes, duration_ms, status)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (run_id, started_at, finished_at, source, instruments, bars, events,
         instruments + bars + events,
         len(passed), len(flagged), json.dumps(note_dicts(flagged)), duration_ms, status),
    )


def count_instruments(c: psycopg.Connection) -> int:
    return c.execute("SELECT COUNT(*) AS n FROM instruments").fetchone()["n"]


def candidates_rows(c: psycopg.Connection) -> list[dict]:
    rows = c.execute(
        """SELECT ticker, total_market_cap_bn,
                  COALESCE(adv_30d_shares,0) * COALESCE(price_usd,0) AS adv_30d_dollar,
                  price_usd, adv_30d_shares, ttm_net_income_positive, free_float_pct, in_sp500
           FROM instruments"""
    ).fetchall()
    return [dict(r) for r in rows]


def events_rows(c: psycopg.Connection) -> list[dict]:
    rows = c.execute(
        """SELECT id, ticker, company_name, action, announce_date, effective_date,
                  est_passive_days_adv, drift_series
           FROM rebalance_events ORDER BY effective_date DESC"""
    ).fetchall()
    return [dict(r) for r in rows]


def runs_rows(c: psycopg.Connection, limit: int = 15) -> list[dict]:
    rows = c.execute(
        """SELECT run_id, started_at, finished_at, source,
                  instruments_upserted, bars_upserted, events_upserted, rows_upserted,
                  qc_passed, qc_flagged, qc_notes, duration_ms, status
           FROM pipeline_runs ORDER BY started_at DESC LIMIT %s""",
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
