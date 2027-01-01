with agg as (
  select period, nsa,
    case when nsa='OT' then 0 else count(distinct lei_code) end as named_bank_count,
    case when nsa='OT' then 1 else 0 end as aggregate_row_count,
    round(sum(amount), 4) as sovereign_direct_exposure_eur_million
  from {{ ref('stg_eba_sovereign') }} group by period, nsa
), decoded as (
  select s.nsa, string_agg(distinct s.country || '=' || c.country_label, '; ' order by s.country || '=' || c.country_label) as country_codes_decoded
  from {{ ref('stg_eba_sovereign') }} s
  left join {{ ref('eba_country_codes') }} c on c.country_code::text = s.country
  group by s.nsa
)
select a.period, a.nsa, a.nsa as nsa_label, a.named_bank_count, a.aggregate_row_count,
       a.sovereign_direct_exposure_eur_million, d.country_codes_decoded
from agg a left join decoded d on d.nsa = a.nsa
