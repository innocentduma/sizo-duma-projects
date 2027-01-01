-- REC-EBA-CRE-001: locked 202506 credit totals, tolerance 0.01 EUR million
select * from (
  select sum(original_exposure_eur_million) as v, 13231600.2369 as expected from {{ ref('mart_eba_credit_by_nsa') }}
  union all select sum(exposure_value_eur_million), 11567577.8529 from {{ ref('mart_eba_credit_by_nsa') }}
  union all select sum(risk_exposure_amount_eur_million), 7875493.6455 from {{ ref('mart_eba_credit_by_nsa') }}
  union all select sum(risk_exposure_amount_sta_eur_million), 3891192.4462 from {{ ref('mart_eba_credit_by_nsa') }}
  union all select sum(risk_exposure_amount_irb_eur_million), 3984301.1993 from {{ ref('mart_eba_credit_by_nsa') }}
) t where abs(v - expected) > 0.01
