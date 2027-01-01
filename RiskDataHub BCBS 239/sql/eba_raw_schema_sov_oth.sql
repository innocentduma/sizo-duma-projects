-- Raw EBA sovereign source (tr_sov.csv). Codes kept as text.
CREATE TABLE IF NOT EXISTS raw.eba_sovereign_source (
    lei_code text, nsa text, period char(6), item text, label text,
    country text, accounting_portfolio text, maturity text,
    amount numeric(20,8), row_no text, column_no text, sheet text
);
CREATE INDEX IF NOT EXISTS ix_eba_sov_period_item ON raw.eba_sovereign_source (period, item);
-- Raw EBA other source (tr_oth.csv), includes own funds item 2520101.
CREATE TABLE IF NOT EXISTS raw.eba_other_source (
    lei_code text, nsa text, period char(6), item text, label text,
    assets_fv text, assets_stages text, exposure text, financial_instruments text,
    amount numeric(20,8), fin_end_year text, n_quarters text,
    row_no text, column_no text, sheet text
);
CREATE INDEX IF NOT EXISTS ix_eba_oth_period_item ON raw.eba_other_source (period, item);