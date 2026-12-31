-- Load derived EBA CSVs for period 202506. Run psql from project root so paths resolve.
BEGIN;
CREATE TEMP TABLE tmp_own (nsa text, nsa_label text, named_bank_count int, aggregate_row_count int, own_funds_eur_million numeric(20,4)) ON COMMIT DROP;
\copy tmp_own FROM 'data/derived/own_funds_by_nsa_202506.csv' WITH (FORMAT csv, HEADER true)
INSERT INTO mart.eba_own_funds_by_nsa SELECT '202506', * FROM tmp_own
ON CONFLICT (period, nsa) DO UPDATE SET own_funds_eur_million = EXCLUDED.own_funds_eur_million;

CREATE TEMP TABLE tmp_sov (nsa text, nsa_label text, named_bank_count int, aggregate_row_count int, sovereign_direct_exposure_eur_million numeric(20,4), country_codes_decoded text) ON COMMIT DROP;
\copy tmp_sov FROM 'data/derived/sovereign_by_nsa_202506.csv' WITH (FORMAT csv, HEADER true)
INSERT INTO mart.eba_sovereign_by_nsa SELECT '202506', * FROM tmp_sov
ON CONFLICT (period, nsa) DO UPDATE SET sovereign_direct_exposure_eur_million = EXCLUDED.sovereign_direct_exposure_eur_million;

CREATE TEMP TABLE tmp_cre (nsa text, nsa_label text, named_bank_count int, aggregate_row_count int, original_exposure_eur_million numeric(20,4), exposure_value_eur_million numeric(20,4), risk_exposure_amount_sta_eur_million numeric(20,4), risk_exposure_amount_irb_eur_million numeric(20,4), risk_exposure_amount_eur_million numeric(20,4)) ON COMMIT DROP;
\copy tmp_cre FROM 'data/derived/credit_by_nsa_202506.csv' WITH (FORMAT csv, HEADER true)
INSERT INTO mart.eba_credit_by_nsa SELECT '202506', * FROM tmp_cre
ON CONFLICT (period, nsa) DO UPDATE SET risk_exposure_amount_eur_million = EXCLUDED.risk_exposure_amount_eur_million;
COMMIT;