select period, nsa, nsa as nsa_label,
  case when nsa='OT' then 0 else count(distinct lei_code) filter (where item='2520501') end as named_bank_count,
  case when nsa='OT' then 1 else 0 end as aggregate_row_count,
  round(sum(amount) filter (where item='2520501'), 4) as original_exposure_eur_million,
  round(sum(amount) filter (where item='2520521'), 4) as exposure_value_eur_million,
  round(sum(amount) filter (where item='2520531' and portfolio='1'), 4) as risk_exposure_amount_sta_eur_million,
  round(sum(amount) filter (where item='2520531' and portfolio='2'), 4) as risk_exposure_amount_irb_eur_million,
  round(sum(amount) filter (where item='2520531'), 4) as risk_exposure_amount_eur_million
from {{ ref('stg_eba_credit') }} group by period, nsa
