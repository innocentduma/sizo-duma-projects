select period, nsa, lei_code, country, amount
from {{ source('eba_raw','eba_sovereign_source') }}
where period = '{{ var("eba_period","202506") }}'
  and item='2520810' and maturity='8'
