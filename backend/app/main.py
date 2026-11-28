"""FastAPI app: the six API routes + static SPA mount."""
from __future__ import annotations

import pathlib

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import benchmarks, db, math_engine
from .ingest import run as ingest_run

app = FastAPI(title="rebalance-flow", version="1.0.0",
              description="Open-data index rebalance flow estimator (public data only)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def _bootstrap() -> None:
    """Fresh container: schema + seed data on first boot (idempotent)."""
    try:
        db.init_schema()
        with db.conn() as c:
            n = c.execute("SELECT COUNT(*) FROM instruments").fetchone()[0]
        if n == 0:
            ingest_run()
    except Exception:  # noqa: BLE001 - a cold DB must not stop the app from serving
        pass



_CANDIDATES = [
    pathlib.Path(__file__).resolve().parent.parent / "frontend" / "dist",   # container: /app/app/main.py -> /app/frontend/dist
    pathlib.Path(__file__).resolve().parent.parent.parent / "frontend" / "dist",  # repo: backend/app/main.py -> repo/frontend/dist
]
FRONTEND_DIST = next((p for p in _CANDIDATES if p.is_dir()), _CANDIDATES[0])


class FlowInput(BaseModel):
    price_usd: float = Field(gt=0)
    total_market_cap_bn: float = Field(gt=0)
    free_float_pct: float = Field(gt=0, le=100)
    tracking_aum_bn: float = Field(default=7000.0, gt=0)
    index_total_float_mcap_bn: float = Field(default=48000.0, gt=0)
    adv_30d_shares: int = Field(gt=0)
    override_weight_pct: float | None = Field(default=None, gt=0, le=100)


@app.get("/api/health")
def health():
    with db.conn() as c:
        n = c.execute("SELECT COUNT(*) FROM instruments").fetchone()[0]
        last = c.execute("SELECT run_id FROM pipeline_runs ORDER BY started_at DESC LIMIT 1").fetchone()
    return {"status": "ok", "db": "ok", "instruments": n, "last_run_id": last[0] if last else None}


@app.post("/api/ingest")
def ingest():
    return ingest_run()


@app.get("/api/candidates")
def candidates(index: str = "sp500"):
    if index != "sp500":
        raise HTTPException(400, "only the S&P 500 screen is implemented")
    with db.conn() as c:
        rows = c.execute(
            """SELECT ticker, total_market_cap_bn,
                      COALESCE(adv_30d_shares,0) * COALESCE(price_usd,0) AS adv_30d_dollar,
                      price_usd, adv_30d_shares, ttm_net_income_positive, free_float_pct, in_sp500
               FROM instruments"""
        ).fetchall()
    keys = ("ticker", "total_market_cap_bn", "adv_30d_dollar", "price_usd",
            "adv_30d_shares", "ttm_net_income_positive", "free_float_pct", "in_sp500")
    return {"candidates": math_engine.screen_candidates([dict(zip(keys, r)) for r in rows])}


@app.post("/api/flows/estimate")
def flows(inp: FlowInput):
    est = math_engine.estimate_flow(**inp.model_dump())
    return {"estimate": est, "sensitivity": math_engine.float_sensitivity(
        {**inp.model_dump(), "override_weight_pct": inp.override_weight_pct})}


@app.get("/api/events/historical")
def events():
    with db.conn() as c:
        rows = c.execute(
            """SELECT id, ticker, company_name, action, announce_date, effective_date,
                      est_passive_days_adv, drift_series
               FROM rebalance_events ORDER BY effective_date DESC"""
        ).fetchall()
    keys = ("id", "ticker", "company_name", "action", "announce_date", "effective_date",
            "est_passive_days_adv", "drift_series")
    return {"events": [dict(zip(keys, r)) for r in rows]}


@app.get("/api/pipeline/status")
def pipeline_status():
    with db.conn() as c:
        rows = c.execute(
            """SELECT run_id, started_at, finished_at, rows_upserted, qc_passed,
                      qc_flagged, qc_notes, duration_ms, status
               FROM pipeline_runs ORDER BY started_at DESC LIMIT 15"""
        ).fetchall()
    keys = ("run_id", "started_at", "finished_at", "rows_upserted", "qc_passed",
            "qc_flagged", "qc_notes", "duration_ms", "status")
    return {"runs": [dict(zip(keys, r)) for r in rows]}


@app.get("/api/benchmarks")
def get_benchmarks():
    return {"benchmarks": benchmarks.run_benchmarks()}


if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="spa")
