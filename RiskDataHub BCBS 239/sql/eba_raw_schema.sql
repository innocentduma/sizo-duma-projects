-- Raw EBA credit source (tr_cre.csv), all periods. Codes kept as text to preserve values.
CREATE TABLE IF NOT EXISTS raw.eba_credit_source (
    lei_code text,
    nsa text,
    period char(6),
    item text,
    label text,
    portfolio text,
    country text,
    country_rank text,
    exposure text,
    status text,
    perf_status text,
    nace_codes text,
    amount numeric(20,8),
    row_no text,
    column_no text,
    sheet text
);
CREATE INDEX IF NOT EXISTS ix_eba_credit_period_item ON raw.eba_credit_source (period, item);
CREATE INDEX IF NOT EXISTS ix_eba_credit_nsa ON raw.eba_credit_source (nsa);
CREATE INDEX IF NOT EXISTS ix_eba_credit_lei ON raw.eba_credit_source (lei_code);