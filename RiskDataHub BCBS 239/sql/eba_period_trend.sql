-- EBA period trends from raw source, EUR million.
-- Credit: item 2520531 both portfolios. Own funds: 2520101. Sovereign: 2520810 maturity 8.

-- T1 Totals by period with change vs previous period
WITH totals AS (
  SELECT 'credit_risk_amount' AS measure, period, SUM(amount) AS total
  FROM raw.eba_credit_source
  WHERE item='2520531' AND exposure='0' AND status='0' AND perf_status='0'
  GROUP BY period
  UNION ALL
  SELECT 'own_funds', period, SUM(amount) FROM raw.eba_other_source
  WHERE item='2520101' AND assets_fv='0' AND assets_stages='0'
    AND exposure='0' AND financial_instruments='0'
  GROUP BY period
  UNION ALL
  SELECT 'sovereign', period, SUM(amount) FROM raw.eba_sovereign_source
  WHERE item='2520810' AND maturity='8'
  GROUP BY period
)
SELECT measure, period, total,
       total - LAG(total) OVER (PARTITION BY measure ORDER BY period) AS change_eur_million,
       ROUND(100 * (total / LAG(total) OVER (PARTITION BY measure ORDER BY period) - 1), 4)
         AS change_pct
FROM totals ORDER BY measure, period;

-- T2 NSA credit risk amount change, latest two periods
WITH nsa_period AS (
  SELECT nsa, period, SUM(amount) AS risk_amount
  FROM raw.eba_credit_source
  WHERE item='2520531' AND exposure='0' AND status='0' AND perf_status='0'
    AND period IN ('202503','202506')
  GROUP BY nsa, period
), pivoted AS (
  SELECT nsa,
    SUM(risk_amount) FILTER (WHERE period='202503') AS amount_202503,
    SUM(risk_amount) FILTER (WHERE period='202506') AS amount_202506
  FROM nsa_period GROUP BY nsa
)
SELECT nsa, amount_202503, amount_202506,
       amount_202506 - amount_202503 AS change_eur_million,
       ROUND(100 * (amount_202506 / NULLIF(amount_202503,0) - 1), 4) AS change_pct
FROM pivoted ORDER BY change_eur_million DESC;
-- T3 Population check: distinct LEI by period for NSA with breaks
SELECT nsa, period, COUNT(DISTINCT lei_code) AS leis
FROM raw.eba_credit_source
WHERE item='2520531' AND nsa IN ('NO','LI','NL','OT')
GROUP BY nsa, period ORDER BY nsa, period;