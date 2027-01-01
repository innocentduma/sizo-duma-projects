-- Source-to-mart credit reconciliation, period 202506, EUR million.
-- Portfolio 1 = STA, portfolio 2 = IRB for item 2520531.

-- S1 Source totals vs locked totals
SELECT item, portfolio, COUNT(*) AS rows, SUM(amount) AS source_total
FROM raw.eba_credit_source
WHERE period = '202506' AND item IN ('2520501','2520521','2520531')
  AND exposure = '0' AND status = '0' AND perf_status = '0'
GROUP BY item, portfolio ORDER BY item, portfolio;

-- S2 Source by NSA vs mart: rows with variance over 0.01 only
WITH src AS (
  SELECT nsa,
    SUM(amount) FILTER (WHERE item='2520501') AS original_exposure,
    SUM(amount) FILTER (WHERE item='2520521') AS exposure_value,
    SUM(amount) FILTER (WHERE item='2520531' AND portfolio='1') AS sta,
    SUM(amount) FILTER (WHERE item='2520531' AND portfolio='2') AS irb,
    SUM(amount) FILTER (WHERE item='2520531') AS risk_amount
  FROM raw.eba_credit_source
  WHERE period='202506' AND item IN ('2520501','2520521','2520531')
    AND exposure='0' AND status='0' AND perf_status='0'
  GROUP BY nsa
)
SELECT s.nsa, s.risk_amount AS source_risk_amount,
       m.risk_exposure_amount_eur_million AS mart_risk_amount,
       s.risk_amount - m.risk_exposure_amount_eur_million AS variance
FROM src s
FULL OUTER JOIN mart.eba_credit_by_nsa m
  ON m.period='202506' AND m.nsa=s.nsa
WHERE s.nsa IS NULL OR m.nsa IS NULL
   OR ABS(s.original_exposure - m.original_exposure_eur_million) > 0.01
   OR ABS(s.exposure_value - m.exposure_value_eur_million) > 0.01
   OR ABS(s.sta - m.risk_exposure_amount_sta_eur_million) > 0.01
   OR ABS(s.irb - m.risk_exposure_amount_irb_eur_million) > 0.01
   OR ABS(s.risk_amount - m.risk_exposure_amount_eur_million) > 0.01;

-- S3 Query plan for period/item filter
EXPLAIN ANALYZE
SELECT nsa, SUM(amount) FROM raw.eba_credit_source
WHERE period='202506' AND item='2520531'
GROUP BY nsa;