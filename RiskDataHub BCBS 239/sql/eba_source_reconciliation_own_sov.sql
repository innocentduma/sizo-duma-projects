-- Own funds and sovereign source-to-mart reconciliation, period 202506, EUR million.
-- Own funds: tr_oth item 2520101, all dimensions 0.
-- Sovereign: tr_sov item 2520810, maturity 8 (total), summed across countries.

-- O1 Source totals vs locked totals
SELECT 'REC-EBA-OWN-001' AS control_id, COUNT(*) AS rows, SUM(amount) AS source_total,
       2057348.18 AS locked_total, SUM(amount) - 2057348.18 AS variance
FROM raw.eba_other_source
WHERE period='202506' AND item='2520101'
  AND assets_fv='0' AND assets_stages='0' AND exposure='0' AND financial_instruments='0'
UNION ALL
SELECT 'REC-EBA-SOV-001', COUNT(*), SUM(amount),
       4014760.6529, SUM(amount) - 4014760.6529
FROM raw.eba_sovereign_source
WHERE period='202506' AND item='2520810' AND maturity='8';

-- O2 Own funds source by NSA vs mart, variance over 0.01 only
WITH src AS (
  SELECT nsa, SUM(amount) AS total FROM raw.eba_other_source
  WHERE period='202506' AND item='2520101'
    AND assets_fv='0' AND assets_stages='0' AND exposure='0' AND financial_instruments='0'
  GROUP BY nsa
)
SELECT s.nsa, s.total AS source_total, m.own_funds_eur_million AS mart_total,
       s.total - m.own_funds_eur_million AS variance
FROM src s FULL OUTER JOIN mart.eba_own_funds_by_nsa m
  ON m.period='202506' AND m.nsa=s.nsa
WHERE s.nsa IS NULL OR m.nsa IS NULL
   OR ABS(s.total - m.own_funds_eur_million) > 0.01;

-- O3 Sovereign source by NSA vs mart, variance over 0.01 only
WITH src AS (
  SELECT nsa, SUM(amount) AS total FROM raw.eba_sovereign_source
  WHERE period='202506' AND item='2520810' AND maturity='8'
  GROUP BY nsa
)
SELECT s.nsa, s.total AS source_total,
       m.sovereign_direct_exposure_eur_million AS mart_total,
       s.total - m.sovereign_direct_exposure_eur_million AS variance
FROM src s FULL OUTER JOIN mart.eba_sovereign_by_nsa m
  ON m.period='202506' AND m.nsa=s.nsa
WHERE s.nsa IS NULL OR m.nsa IS NULL
   OR ABS(s.total - m.sovereign_direct_exposure_eur_million) > 0.01;