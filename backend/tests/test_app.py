"""DB-dependent tests: API contract, ingest idempotency, real benchmarks.

Requires a reachable Postgres at REBALANCE_DSN (docker compose up -d postgres).
Everything that can run without infrastructure lives in test_math.py / test_derive.py.
"""
from __future__ import annotations

import os
import socket
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient

DSN = os.environ.setdefault(
    "REBALANCE_DSN", "postgresql://rebalance:rebalance@127.0.0.1:5433/rebalance"
)


def _db_reachable() -> bool:
    parsed = urlparse(DSN)
    try:
        with socket.create_connection((parsed.hostname, parsed.port or 5432), timeout=2):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _db_reachable(), reason="Postgres not reachable")

from app import db  # noqa: E402
from app.ingest import run as ingest_run  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def _ingested():
    db.init_schema()
    ingest_run()
    yield


def test_health_ok():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["db"] == "ok" and body["instruments"] > 0


def test_flows_estimate_contract():
    r = client.post("/api/flows/estimate", json={
        "price_usd": 250.0, "total_market_cap_bn": 100.0, "free_float_pct": 12.0,
        "tracking_aum_bn": 7000.0, "index_total_float_mcap_bn": 48000.0,
        "adv_30d_shares": 5_000_000,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["estimate"]["days_of_adv"] > 0
    assert len(body["sensitivity"]) == 7  # the 7 float steps


def test_flows_estimate_rejects_float_101():
    r = client.post("/api/flows/estimate", json={
        "price_usd": 250.0, "total_market_cap_bn": 100.0, "free_float_pct": 101.0,
        "tracking_aum_bn": 7000.0, "index_total_float_mcap_bn": 48000.0,
        "adv_30d_shares": 5_000_000,
    })
    assert r.status_code == 422


def test_candidates_returns_ranked_list():
    r = client.get("/api/candidates")
    assert r.status_code == 200
    cands = r.json()["candidates"]
    assert isinstance(cands, list)
    if cands:
        assert cands == sorted(cands, key=lambda c: -c["days_of_adv"])


def test_historical_events_are_real():
    r = client.get("/api/events/historical")
    assert r.status_code == 200
    events = r.json()["events"]
    assert len(events) >= 5
    for e in events:
        assert e["est_passive_days_adv"] is None  # never invented
        assert len(e["drift_series"]) >= 10
        offs = [p["day_offset"] for p in e["drift_series"]]
        assert offs[0] <= 0 and offs[-1] >= 0


def test_pipeline_status_lists_runs():
    r = client.get("/api/pipeline/status")
    assert r.status_code == 200
    runs = r.json()["runs"]
    assert len(runs) >= 1
    assert runs[0]["status"] in ("ok", "warn")


def test_benchmarks_return_real_timings():
    r = client.get("/api/benchmarks")
    assert r.status_code == 200
    bms = r.json()["benchmarks"]
    assert len(bms) == 3
    for b in bms:
        assert b["execution_time_ms"] >= 0
        assert b["query"] in ("candidate_screen", "latest_bars_join", "pipeline_history")


def test_ingest_is_idempotent():
    """Running ingest twice must leave identical row counts everywhere."""
    with db.conn() as c:
        before = [
            c.execute("SELECT COUNT(*) FROM instruments").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM rebalance_events").fetchone()[0],
        ]
    ingest_run()
    with db.conn() as c:
        after = [
            c.execute("SELECT COUNT(*) FROM instruments").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0],
            c.execute("SELECT COUNT(*) FROM rebalance_events").fetchone()[0],
        ]
    assert before == after
