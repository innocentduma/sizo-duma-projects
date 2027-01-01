-- Load tr_cre.csv via text staging: empty Amount becomes NULL, not a COPY failure.
BEGIN;
CREATE TEMP TABLE tmp_cre (lei_code text, nsa text, period text, item text, label text,
  portfolio text, country text, country_rank text, exposure text, status text,
  perf_status text, nace_codes text, amount text, row_no text, column_no text, sheet text)
  ON COMMIT DROP;
\copy tmp_cre FROM 'data/public/tr_cre.csv' WITH (FORMAT csv, HEADER true)
TRUNCATE raw.eba_credit_source;
INSERT INTO raw.eba_credit_source
SELECT lei_code, nsa, period, item, label, portfolio, country, country_rank, exposure,
       status, perf_status, nace_codes, NULLIF(amount, '')::numeric(20,8),
       row_no, column_no, sheet
FROM tmp_cre;
COMMIT;