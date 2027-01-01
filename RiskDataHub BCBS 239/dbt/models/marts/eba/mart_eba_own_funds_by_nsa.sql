select period, nsa, nsa as nsa_label,
  case when nsa='OT' then 0 else count(distinct lei_code) end as named_bank_count,
  case when nsa='OT' then 1 else 0 end as aggregate_row_count,
  round(sum(amount), 4) as own_funds_eur_million
from {{ ref('stg_eba_own_funds') }} group by period, nsa
