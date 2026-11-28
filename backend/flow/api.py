"""HTTP transport only: parse -> call layer below -> return. Zero SQL here."""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from . import benchmarks, db, math, pipeline, repository
from .schemas import FlowInput

log = logging.getLogger("flow.api")
router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    try:
        with db.conn() as c:
            n = repository.count_instruments(c)
            last = c.execute(
                "SELECT run_id FROM pipeline_runs ORDER BY started_at DESC LIMIT 1"
            ).fetchone()
    except Exception:  # noqa: BLE001 - health must report, not raise
        log.exception("health check: database unreachable")
        return {"status": "degraded", "db": "error", "instruments": None, "last_run_id": None}
    return {"status": "ok", "db": "ok", "instruments": n,
            "last_run_id": last["run_id"] if last else None}


@router.post("/ingest")
def ingest():
    return pipeline.run()


@router.get("/candidates")
def candidates(index: str = "sp500"):
    if index != "sp500":
        raise HTTPException(400, "only the S&P 500 screen is implemented")
    with db.conn() as c:
        rows = repository.candidates_rows(c)
    s = db.settings()
    return {"candidates": math.screen_candidates(
        rows,
        tracking_aum_bn=s.tracking_aum_bn,
        index_total_float_mcap_bn=s.index_total_float_mcap_bn,
        assumed_free_float_pct=s.assumed_free_float_pct,
    )}


@router.post("/flows/estimate")
def flows(inp: FlowInput):
    est = math.estimate_flow(**inp.model_dump())
    return {"estimate": est, "sensitivity": math.float_sensitivity(inp.model_dump())}


@router.get("/events/historical")
def events():
    with db.conn() as c:
        return {"events": repository.events_rows(c)}


@router.get("/pipeline/status")
def pipeline_status():
    with db.conn() as c:
        return {"runs": repository.runs_rows(c)}


@router.get("/benchmarks")
def get_benchmarks():
    return {"benchmarks": benchmarks.run_benchmarks()}
