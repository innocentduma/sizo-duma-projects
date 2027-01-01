-- Load synthetic pipeline outputs. Pass -v run_id=RUN-... -v as_of=2026-09-30
BEGIN;
INSERT INTO audit.pipeline_run (run_id, started_at, completed_at, source_snapshot, code_version, status, input_rows, output_rows, quality_gate)
VALUES (:'run_id', now(), now(), 'data/synthetic/exposures.csv', 'local', 'SUCCESS', 100000, 100000, 'FAIL')
ON CONFLICT (run_id) DO NOTHING;

CREATE TEMP TABLE tmp_exp (exposure_id text, counterparty_id text, lei text, country char(2),
  sector text, currency char(3), exposure_eur numeric(20,2), limit_eur numeric(20,2),
  pd numeric(12,8), lgd numeric(12,8), collateral_eur numeric(20,2),
  collateral_valuation_date date, rating text, is_npl boolean, source_system text,
  as_of_date date) ON COMMIT DROP;
\copy tmp_exp FROM 'data/synthetic/exposures.csv' WITH (FORMAT csv, HEADER true)
DELETE FROM raw.exposures WHERE ingestion_run_id = :'run_id';
INSERT INTO raw.exposures SELECT *, :'run_id' FROM tmp_exp;

CREATE TEMP TABLE tmp_cp (counterparty_id text, exposure_eur numeric(20,2),
  records bigint, expected_loss_eur numeric(20,2)) ON COMMIT DROP;
\copy tmp_cp FROM 'outputs/counterparty_exposure.csv' WITH (FORMAT csv, HEADER true)
DELETE FROM mart.counterparty_exposure WHERE run_id = :'run_id';
INSERT INTO mart.counterparty_exposure
SELECT :'as_of'::date, counterparty_id, exposure_eur, records, expected_loss_eur, :'run_id'
FROM tmp_cp;

CREATE TEMP TABLE tmp_qi (issue_id text, record_id text, rule_id text, severity text,
  field text, detail text, status text, owner text) ON COMMIT DROP;
\copy tmp_qi FROM 'outputs/quality_issues.csv' WITH (FORMAT csv, HEADER true)
DELETE FROM audit.quality_issue WHERE run_id = :'run_id';
INSERT INTO audit.quality_issue (issue_id, run_id, record_id, rule_id, severity, status, owner, detail)
SELECT issue_id, :'run_id', record_id, rule_id, severity, status, owner,
       field || ': ' || detail FROM tmp_qi;
COMMIT;