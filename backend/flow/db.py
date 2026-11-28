"""Postgres access: pool, transactions, schema init. All SQL lives in repository.py."""
from __future__ import annotations

import pathlib
from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config

SCHEMA_PATH = pathlib.Path(__file__).resolve().parent / "schema.sql"

_pool: ConnectionPool | None = None
_settings: config.Settings | None = None


def settings() -> config.Settings:
    global _settings
    if _settings is None:
        _settings = config.load()
    return _settings


def set_settings(s: config.Settings) -> None:
    """Test hook: install explicit settings (and drop any existing pool)."""
    global _settings, _pool
    _settings = s
    if _pool is not None:
        _pool.close()
        _pool = None


def pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        s = settings()
        _pool = ConnectionPool(
            s.dsn, min_size=s.pool_min, max_size=s.pool_max, open=True,
            kwargs={"row_factory": dict_row},
        )
    return _pool


def conn() -> psycopg.Connection:
    """Plain pooled connection. Commits on clean exit, rolls back on error."""
    return pool().connection()


@contextmanager
def tx() -> Iterator[psycopg.Connection]:
    """Alias with an explicit name for write paths."""
    with pool().connection() as c:
        yield c


def close_pool() -> None:
    """Shut the pool down cleanly (lifespan shutdown / tests)."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def init_schema() -> None:
    with conn() as c:
        c.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
