-- RiskDataHub BCBS 239: reconciliation and data-quality queries
-- Synthetic exposures only. EBA real data is never blended with these tables.

-- Q1 Duplicate exposure_id within an ingestion run (Cookbook 11: duplicates)
SELECT ingestion_run_id, exposure_id, COUNT(*) AS row_count
FROM raw.exposures
GROUP BY ingestion_run_id, exposure_id
HAVING COUNT(*) > 1;

-- Q2 Invalid risk parameters and amounts (Cookbook 7: numbers)
SELECT exposure_id, pd, lgd, exposure_eur, limit_eur, collateral_eur
FROM raw.exposures
WHERE pd NOT BETWEEN 0 AND 1
   OR lgd NOT BETWEEN 0 AND 1
   OR exposure_eur < 0 OR limit_eur < 0 OR collateral_eur < 0;

-- Q3 Missing LEI and stale collateral valuation > 365 days (Cookbook 8: dates; DQ-TIM-001)
SELECT exposure_id, counterparty_id, lei, collateral_valuation_date,
       as_of_date - collateral_valuation_date AS valuation_age_days
FROM raw.exposures
WHERE lei IS NULL OR lei = ''
   OR as_of_date - collateral_valuation_date > 365;

-- Q4 Counterparty roll-up from raw vs mart, variance per counterparty (Cookbook 3: joins)
WITH raw_rollup AS (
    SELECT as_of_date, counterparty_id,
           SUM(exposure_eur) AS raw_exposure_eur,
           COUNT(*) AS raw_count,
           SUM(exposure_eur * pd * lgd) AS raw_expected_loss_eur
    FROM raw.exposures
    GROUP BY as_of_date, counterparty_id
)
SELECT r.as_of_date, r.counterparty_id,
       r.raw_exposure_eur, m.exposure_eur AS mart_exposure_eur,
       m.exposure_eur - r.raw_exposure_eur AS variance_eur,
       r.raw_count, m.exposure_count
FROM raw_rollup r
FULL OUTER JOIN mart.counterparty_exposure m
  ON m.as_of_date = r.as_of_date
 AND m.counterparty_id = r.counterparty_id
WHERE m.counterparty_id IS NULL
   OR r.counterparty_id IS NULL
   OR ABS(m.exposure_eur - r.raw_exposure_eur) > 0.01
   OR m.exposure_count <> r.raw_count;

-- Q5 Concentration: rank, share of total, cumulative share (Cookbook 11, 14.12, App A windows)
SELECT counterparty_id, exposure_eur,
       RANK() OVER (ORDER BY exposure_eur DESC) AS exposure_rank,
       ROUND(100 * exposure_eur / SUM(exposure_eur) OVER (), 4) AS share_of_total_pct,
       ROUND(100 * SUM(exposure_eur) OVER (ORDER BY exposure_eur DESC)
             / SUM(exposure_eur) OVER (), 4) AS cumulative_share_pct
FROM mart.counterparty_exposure
WHERE as_of_date = (SELECT MAX(as_of_date) FROM mart.counterparty_exposure)
ORDER BY exposure_eur DESC;

-- Q6 Exposure by country and sector with subtotals (Cookbook 12: reporting/reshaping)
SELECT country, sector, COUNT(*) AS exposure_count, SUM(exposure_eur) AS exposure_eur
FROM raw.exposures
GROUP BY GROUPING SETS ((country, sector), (country), ())
ORDER BY country NULLS LAST, sector NULLS LAST;

-- Q7 Open quality issues by rule and severity (Cookbook 12: pivot-style summary)
SELECT rule_id, severity, status, COUNT(*) AS issue_count
FROM audit.quality_issue
GROUP BY rule_id, severity, status
ORDER BY rule_id, severity, status;

-- Q8 Latest pipeline run and reconciliation status (Cookbook 11: top-n)
SELECT run_id, started_at, completed_at, status, input_rows, output_rows,
       reconciliation_variance, quality_gate
FROM audit.pipeline_run
ORDER BY started_at DESC
LIMIT 1;
