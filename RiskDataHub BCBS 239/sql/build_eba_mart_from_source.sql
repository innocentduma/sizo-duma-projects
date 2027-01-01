-- Build EBA mart tables for 202506 from raw source tables. EUR million.
-- Named banks = distinct LEI per NSA; OT is the aggregate row (named 0, aggregate 1).
BEGIN;

DELETE FROM mart.eba_own_funds_by_nsa WHERE period='202506';
INSERT INTO mart.eba_own_funds_by_nsa
SELECT '202506', nsa, nsa,
       CASE WHEN nsa='OT' THEN 0 ELSE COUNT(DISTINCT lei_code) END,
       CASE WHEN nsa='OT' THEN 1 ELSE 0 END,
       SUM(amount)
FROM raw.eba_other_source
WHERE period='202506' AND item='2520101'
  AND assets_fv='0' AND assets_stages='0' AND exposure='0' AND financial_instruments='0'
GROUP BY nsa;

CREATE TEMP TABLE tmp_decoded ON COMMIT DROP AS
SELECT nsa, country_codes_decoded FROM mart.eba_sovereign_by_nsa WHERE period='202506';
DELETE FROM mart.eba_sovereign_by_nsa WHERE period='202506';
INSERT INTO mart.eba_sovereign_by_nsa
SELECT '202506', s.nsa, s.nsa,
       CASE WHEN s.nsa='OT' THEN 0 ELSE COUNT(DISTINCT s.lei_code) END,
       CASE WHEN s.nsa='OT' THEN 1 ELSE 0 END,
       SUM(s.amount), MAX(d.country_codes_decoded)
FROM raw.eba_sovereign_source s
LEFT JOIN tmp_decoded d ON d.nsa=s.nsa
WHERE s.period='202506' AND s.item='2520810' AND s.maturity='8'
GROUP BY s.nsa;

DELETE FROM mart.eba_credit_by_nsa WHERE period='202506';
INSERT INTO mart.eba_credit_by_nsa
SELECT '202506', nsa, nsa,
       CASE WHEN nsa='OT' THEN 0 ELSE COUNT(DISTINCT lei_code) FILTER (WHERE item='2520501') END,
       CASE WHEN nsa='OT' THEN 1 ELSE 0 END,
       SUM(amount) FILTER (WHERE item='2520501'),
       SUM(amount) FILTER (WHERE item='2520521'),
       SUM(amount) FILTER (WHERE item='2520531' AND portfolio='1'),
       SUM(amount) FILTER (WHERE item='2520531' AND portfolio='2'),
       SUM(amount) FILTER (WHERE item='2520531')
FROM raw.eba_credit_source
WHERE period='202506' AND item IN ('2520501','2520521','2520531')
  AND exposure='0' AND status='0' AND perf_status='0'
GROUP BY nsa;
COMMIT;