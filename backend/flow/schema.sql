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
    ttm_net_income_positive BOOLEAN,  -- nullable: unknown earnings are a fact, not a yes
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
    instruments_upserted INTEGER NOT NULL DEFAULT 0,
    bars_upserted INTEGER NOT NULL DEFAULT 0,
    events_upserted INTEGER NOT NULL DEFAULT 0,
    rows_upserted INTEGER NOT NULL,
    qc_passed INTEGER NOT NULL,
    qc_flagged INTEGER NOT NULL,
    qc_notes JSONB NOT NULL,
    duration_ms DOUBLE PRECISION NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok', 'warn', 'error'))
);
CREATE INDEX IF NOT EXISTS idx_pipeline_runs_started ON pipeline_runs(started_at DESC);

-- migration for databases created by the old app (CREATE IF NOT EXISTS won't add these)
ALTER TABLE pipeline_runs ADD COLUMN IF NOT EXISTS instruments_upserted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE pipeline_runs ADD COLUMN IF NOT EXISTS bars_upserted INTEGER NOT NULL DEFAULT 0;
ALTER TABLE pipeline_runs ADD COLUMN IF NOT EXISTS events_upserted INTEGER NOT NULL DEFAULT 0;
-- honesty migration: unknown earnings must be representable
ALTER TABLE instruments ALTER COLUMN ttm_net_income_positive DROP NOT NULL;

-- Drop runs recorded by the v1 app: its qc_notes are prose strings, which
-- violate the v2 contract (structured {ticker, code, detail} objects).
DELETE FROM pipeline_runs
WHERE jsonb_typeof(qc_notes) = 'array'
  AND EXISTS (
    SELECT 1 FROM jsonb_array_elements(qc_notes) AS el
    WHERE jsonb_typeof(el.value) = 'string'
  );
