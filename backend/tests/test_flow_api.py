"""flow backend DB tests + old-vs-new endpoint parity.

Requires a reachable Postgres at REBALANCE_DSN. Data state is produced by the OLD
ingest (the reference), so read parity compares both apps on identical rows.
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

from app import db as old_db  # noqa: E402
from app.ingest import run as old_ingest  # noqa: E402
from app.main import app as old_app  # noqa: E402
from flow import db as new_db, pipeline  # noqa: E402
from flow.main import app as new_app  # noqa: E402

old_client = TestClient(old_app)
new_client = TestClient(new_app)


@pytest.fixture(scope="module", autouse=True)
def _seeded():
    old_db.init_schema()
    new_db.init_schema()  # applies flow's additive migrations (split counts, nullable ttm)
    old_ingest()       # reference data state
    pipeline.run()     # flow rewrites rows under its own honest rules (announce NULL, ttm NULL)
    yield


# ---- flow API contract ---------------------------------------------------------

def test_health_ok():
    r = new_client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["db"] == "ok" and body["instruments"] > 0
    assert body["last_run_id"]


def test_flows_estimate_contract():
    r = new_client.post("/api/flows/estimate", json={
        "price_usd": 250.0, "total_market_cap_bn": 100.0, "free_float_pct": 12.0,
        "tracking_aum_bn": 7000.0, "index_total_float_mcap_bn": 48000.0,
        "adv_30d_shares": 5_000_000,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["estimate"]["days_of_adv"] > 0
    assert len(body["sensitivity"]) == 7


def test_flows_estimate_rejects_float_101():
    r = new_client.post("/api/flows/estimate", json={
        "price_usd": 250.0, "total_market_cap_bn": 100.0, "free_float_pct": 101.0,
        "tracking_aum_bn": 7000.0, "index_total_float_mcap_bn": 48000.0,
        "adv_30d_shares": 5_000_000,
    })
    assert r.status_code == 422


def test_candidates_ranked():
    r = new_client.get("/api/candidates")
    assert r.status_code == 200
    cands = r.json()["candidates"]
    assert cands == sorted(cands, key=lambda c: -c["days_of_adv"])


def test_events_honest():
    events = new_client.get("/api/events/historical").json()["events"]
    assert len(events) >= 5
    for e in events:
        assert e["est_passive_days_adv"] is None       # never invented
        assert e["announce_date"] is None              # not a public fact: stays null
        assert len(e["drift_series"]) == 21            # -10..+10 trading days
        offs = [p["day_offset"] for p in e["drift_series"]]
        assert offs == list(range(-10, 11))


def test_pipeline_runs_split_counts():
    runs = new_client.get("/api/pipeline/status").json()["runs"]
    assert len(runs) >= 1
    latest = runs[0]
    assert latest["status"] in ("ok", "warn")
    assert latest["instruments_upserted"] > 0
    assert latest["bars_upserted"] > 0
    assert latest["instruments_upserted"] + latest["bars_upserted"] + latest["events_upserted"] \
        == latest["rows_upserted"]
    assert all(isinstance(n, dict) and {"ticker", "code", "detail"} <= set(n)
               for n in latest["qc_notes"])


def test_benchmarks():
    bms = new_client.get("/api/benchmarks").json()["benchmarks"]
    assert len(bms) == 3
    assert all(b["execution_time_ms"] >= 0 for b in bms)


def test_flow_ingest_idempotent():
    with new_db.conn() as c:
        before = [c.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"]
                  for t in ("instruments", "daily_bars", "rebalance_events")]
    pipeline.run()
    with new_db.conn() as c:
        after = [c.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"]
                 for t in ("instruments", "daily_bars", "rebalance_events")]
    assert before == after


# ---- old-vs-new endpoint parity on the same reference data ----------------------

def test_parity_health_and_candidates():
    o, n = old_client.get("/api/health").json(), new_client.get("/api/health").json()
    assert o["status"] == n["status"] == "ok"
    assert o["instruments"] == n["instruments"]

    # Designed difference: flow keeps UNKNOWN earnings (None) in the screen, the
    # old engine drops them. So old candidates must be a subset of new, and every
    # extra new candidate must be exactly a None-earnings row.
    with new_db.conn() as c:
        ttm = {r["ticker"]: r["ttm_net_income_positive"]
               for r in c.execute("SELECT ticker, ttm_net_income_positive FROM instruments").fetchall()}
    o_t = {c_["ticker"] for c_ in old_client.get("/api/candidates").json()["candidates"]}
    n_t = {c_["ticker"] for c_ in new_client.get("/api/candidates").json()["candidates"]}
    assert o_t <= n_t
    assert {t for t in (n_t - o_t) if ttm[t] is not None} == set()


def test_parity_events_drift_content():
    key = lambda e: (e["ticker"], e["effective_date"])  # noqa: E731
    o = {key(e): e for e in old_client.get("/api/events/historical").json()["events"]}
    n = {key(e): e for e in new_client.get("/api/events/historical").json()["events"]}
    assert set(o) == set(n)
    for k in o:
        assert o[k]["company_name"] == n[k]["company_name"]
        assert o[k]["action"] == n[k]["action"]
        # cum returns identical; offsets differ by design (calendar vs trading days)
        assert [p["cum_return_pct"] for p in o[k]["drift_series"]] \
            == [p["cum_return_pct"] for p in n[k]["drift_series"]]


def test_parity_pipeline_runs_old_keys():
    o = old_client.get("/api/pipeline/status").json()["runs"][0]
    n = new_client.get("/api/pipeline/status").json()["runs"][0]
    for k in ("run_id", "rows_upserted", "qc_passed", "qc_flagged", "duration_ms", "status"):
        assert o[k] == n[k], k
