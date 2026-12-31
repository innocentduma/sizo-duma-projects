-- EBA 202506 reconciliation in SQL. EUR million. Synthetic data not used here.

-- E1 Totals vs locked report totals
SELECT 'REC-EBA-OWN-001' AS control_id, SUM(own_funds_eur_million) AS sql_total,
       2057348.18 AS locked_total, SUM(own_funds_eur_million) - 2057348.18 AS variance
FROM mart.eba_own_funds_by_nsa WHERE period = '202506'
UNION ALL
SELECT 'REC-EBA-SOV-001', SUM(sovereign_direct_exposure_eur_million),
       4014760.6529, SUM(sovereign_direct_exposure_eur_million) - 4014760.6529
FROM mart.eba_sovereign_by_nsa WHERE period = '202506'
UNION ALL
SELECT 'REC-EBA-CRE-001', SUM(risk_exposure_amount_eur_million),
       7875493.6455, SUM(risk_exposure_amount_eur_million) - 7875493.6455
FROM mart.eba_credit_by_nsa WHERE period = '202506';

-- E2 STA + IRB must equal risk exposure amount per NSA (tolerance 0.01)
SELECT nsa, risk_exposure_amount_sta_eur_million, risk_exposure_amount_irb_eur_million,
       risk_exposure_amount_eur_million,
       risk_exposure_amount_sta_eur_million + risk_exposure_amount_irb_eur_million
         - risk_exposure_amount_eur_million AS variance
FROM mart.eba_credit_by_nsa
WHERE period = '202506'
  AND ABS(risk_exposure_amount_sta_eur_million + risk_exposure_amount_irb_eur_million
          - risk_exposure_amount_eur_million) > 0.01;

-- E3 Population: 119 named banks, 25 countries plus OT aggregate
SELECT COUNT(*) AS nsa_rows, SUM(named_bank_count) AS named_banks,
       SUM(aggregate_row_count) AS aggregate_rows,
       COUNT(*) FILTER (WHERE nsa = 'OT') AS ot_rows
FROM mart.eba_credit_by_nsa WHERE period = '202506';

-- E4 NSA ranking: credit risk amount, share and cumulative share (window functions)
SELECT nsa, named_bank_count, risk_exposure_amount_eur_million,
       RANK() OVER (ORDER BY risk_exposure_amount_eur_million DESC) AS nsa_rank,
       ROUND(100 * risk_exposure_amount_eur_million
             / SUM(risk_exposure_amount_eur_million) OVER (), 4) AS share_pct,
       ROUND(100 * SUM(risk_exposure_amount_eur_million)
             OVER (ORDER BY risk_exposure_amount_eur_million DESC)
             / SUM(risk_exposure_amount_eur_million) OVER (), 4) AS cumulative_share_pct
FROM mart.eba_credit_by_nsa
WHERE period = '202506'
ORDER BY risk_exposure_amount_eur_million DESC;