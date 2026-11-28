"""Ingest orchestration: seed -> derive -> QC -> persist -> run record.

Reads data/seed_public.json. Inclusion effective dates come from the seed's own
date_added field (Wikipedia truth), not a hardcoded copy. Announce dates are not
public-API facts, so they stay NULL - nothing is invented.
"""
from __future__ import annotations

import datetime as dt
import json
import uuid
from typing import Any

from . import db, repository
from .config import Settings
from .derive import QcNote, derive_instrument, drift_series, note_dicts, qc_checks


def run(settings: Settings | None = None, seed_path: Any = None) -> dict:
    """One ingest pass. Returns the run summary. Idempotent."""
    s = settings or db.settings()
    path = seed_path or s.seed_path
    run_id = str(uuid.uuid4())
    started = dt.datetime.now(dt.timezone.utc)
    seed = json.loads(path.read_text(encoding="utf-8"))

    n_inst = n_bars = n_events = 0
    passed_all: list[QcNote] = []
    flagged_all: list[QcNote] = []

    with db.tx() as c:
        for rec in seed.get("instruments", []):
            inst = derive_instrument(rec)
            passed, flagged = qc_checks(inst, rec.get("bars") or [])
            passed_all += passed
            flagged_all += flagged
            n_inst += repository.upsert_instruments(c, [inst])
            n_bars += repository.upsert_bars(c, inst["ticker"], rec.get("bars") or [])

        # Inclusion events: effective date straight from the seed's date_added.
        # Stale seed-derived events are cleared first so wrong-dated rows from
        # older truth cannot survive a membership correction.
        repository.clear_add_events(c)
        for rec in seed.get("instruments", []):
            eff = rec.get("date_added")
            if not rec.get("in_sp500") or not eff:
                continue
            series = drift_series(rec.get("bars") or [], eff)
            if not series:
                continue
            repository.upsert_event(
                c, ticker=rec["ticker"], company=rec.get("name") or rec["ticker"],
                action="ADD", announce_date=None, effective_date=eff, series=series,
            )
            n_events += 1

        finished = dt.datetime.now(dt.timezone.utc)
        repository.record_run(
            c, run_id=run_id, started_at=started, finished_at=finished,
            source=path.name, instruments=n_inst, bars=n_bars, events=n_events,
            passed=passed_all, flagged=flagged_all,
            duration_ms=(finished - started).total_seconds() * 1000,
        )

    return {
        "run_id": run_id,
        "instruments_upserted": n_inst,
        "bars_upserted": n_bars,
        "events_upserted": n_events,
        "qc_passed": len(passed_all),
        "qc_flagged": len(flagged_all),
        "qc_notes": note_dicts(flagged_all),
        "status": "warn" if flagged_all else "ok",
    }
