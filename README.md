# rebalance-flow

Small public-data tool for estimating passive index rebalance flows (shares to buy/sell, dollar flow, and days of ADV) and checking historical inclusion/exclusion drift.

Built this to learn how the data engineering side of index rebalancing works. Uses public market data only (Nasdaq historical bars + SEC EDGAR XBRL shares outstanding + Wikipedia S&P 500 membership list).

Stack: Python, FastAPI, PostgreSQL, Polars, React/TypeScript. Deployed on my own server with swapdock (https://github.com/M4Marvin/swapdock).

What is actually interesting in the code:

- Idempotent daily ingestion with explicit QC checks (missing ticks, split jumps, missing SEC shares) and a correlation ID per run.
- FastAPI endpoints with OpenAPI docs at `/docs`.
- Query benchmarks (`EXPLAIN ANALYZE`) on `/api/benchmarks` so you can see actual Postgres timings and index usage instead of guessing.
- Automated `pytest` suite covering the flow math, ingestion idempotency, and every API route.

## Honest data notes

- Free float is NOT a free-API fact, so the app never invents it: float is a user input and the eligibility screen states its assumption (50% where unknown).
- Estimated passive flow for historical inclusion events is left null on purpose - the drift charts use real daily bars, the flow math runs on inputs you control.
- ERIE has no XBRL shares-outstanding tag; CZR shares were unavailable; both are QC-flagged, not faked.

## Run it

```bash
docker compose up -d --build          # postgres 16 (127.0.0.1:5433) + app (127.0.0.1:8200)
cd backend && uv sync && uv run pytest tests/ -q    # 12 tests
python3 backend/fetch_seed.py --bars 60 --tickers PLTR,CRWD,DELL,ERIE,SMCI,VST,ARM
curl -X POST localhost:8200/api/ingest               # load the seed snapshot (idempotent)
open http://localhost:8200/                          # SPA + /docs
```

The seed builder (`backend/fetch_seed.py`) re-fetches everything from the public sources and is safe to re-run; the bundled `seed_public.json` is a verified snapshot so startup never depends on those APIs being up.

## API

| Route | What it does |
|---|---|
| `GET /api/health` | DB + last ingest run ID |
| `GET /api/candidates?index=sp500` | public eligibility screen, ranked by days of ADV |
| `POST /api/flows/estimate` | the flow math + float sensitivity curve |
| `GET /api/events/historical` | real S&P 500 inclusion drift (T-10..T+10 returns + volume ratio) |
| `GET /api/pipeline/status` | recent ingest runs, QC counts, correlation IDs |
| `GET /api/benchmarks` | live `EXPLAIN (ANALYZE, FORMAT JSON)` on three real queries |
