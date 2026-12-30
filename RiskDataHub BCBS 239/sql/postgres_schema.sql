CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS mart;
CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS raw.exposures (
    exposure_id text NOT NULL,
    counterparty_id text NOT NULL,
    lei text,
    country char(2) NOT NULL,
    sector text NOT NULL,
    currency char(3) NOT NULL,
    exposure_eur numeric(20, 2) NOT NULL,
    limit_eur numeric(20, 2) NOT NULL,
    pd numeric(12, 8) NOT NULL,
    lgd numeric(12, 8) NOT NULL,
    collateral_eur numeric(20, 2) NOT NULL,
    collateral_valuation_date date NOT NULL,
    rating text NOT NULL,
    is_npl boolean NOT NULL,
    source_system text NOT NULL,
    as_of_date date NOT NULL,
    ingestion_run_id text NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit.pipeline_run (
    run_id text PRIMARY KEY,
    started_at timestamptz NOT NULL,
    completed_at timestamptz,
    source_snapshot text NOT NULL,
    code_version text NOT NULL,
    status text NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    input_rows bigint,
    output_rows bigint,
    reconciliation_variance numeric(20, 2),
    quality_gate text
);

CREATE TABLE IF NOT EXISTS audit.quality_issue (
    issue_id text PRIMARY KEY,
    run_id text NOT NULL REFERENCES audit.pipeline_run(run_id),
    record_id text NOT NULL,
    rule_id text NOT NULL,
    severity text NOT NULL CHECK (severity IN ('HIGH', 'MEDIUM', 'LOW')),
    status text NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'ACCEPTED')),
    owner text NOT NULL,
    detail text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    resolved_at timestamptz
);

CREATE TABLE IF NOT EXISTS mart.counterparty_exposure (
    as_of_date date NOT NULL,
    counterparty_id text NOT NULL,
    exposure_eur numeric(20, 2) NOT NULL,
    exposure_count bigint NOT NULL,
    expected_loss_eur numeric(20, 2) NOT NULL,
    run_id text NOT NULL REFERENCES audit.pipeline_run(run_id),
    PRIMARY KEY (as_of_date, counterparty_id, run_id)
);
