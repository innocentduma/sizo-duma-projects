-- Load tr_sov.csv and tr_oth.csv via text staging; empty Amount becomes NULL.
BEGIN;
CREATE TEMP TABLE tmp_sov (lei_code text, nsa text, period text, item text, label text,
  country text, accounting_portfolio text, maturity text, amount text,
  row_no text, column_no text, sheet text) ON COMMIT DROP;
\copy tmp_sov FROM 'data/public/tr_sov.csv' WITH (FORMAT csv, HEADER true)
TRUNCATE raw.eba_sovereign_source;
INSERT INTO raw.eba_sovereign_source
SELECT lei_code, nsa, period, item, label, country, accounting_portfolio, maturity,
       NULLIF(amount,'')::numeric(20,8), row_no, column_no, sheet FROM tmp_sov;

CREATE TEMP TABLE tmp_oth (lei_code text, nsa text, period text, item text, label text,
  assets_fv text, assets_stages text, exposure text, financial_instruments text,
  amount text, fin_end_year text, n_quarters text, row_no text, column_no text, sheet text)
  ON COMMIT DROP;
\copy tmp_oth FROM 'data/public/tr_oth.csv' WITH (FORMAT csv, HEADER true)
TRUNCATE raw.eba_other_source;
INSERT INTO raw.eba_other_source
SELECT lei_code, nsa, period, item, label, assets_fv, assets_stages, exposure,
       financial_instruments, NULLIF(amount,'')::numeric(20,8),
       fin_end_year, n_quarters, row_no, column_no, sheet FROM tmp_oth;
COMMIT;