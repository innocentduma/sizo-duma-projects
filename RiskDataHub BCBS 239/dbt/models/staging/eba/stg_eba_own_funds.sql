select period, nsa, lei_code, amount
from {{ source('eba_raw','eba_other_source') }}
where period = '{{ var("eba_period","202506") }}'
  and item='2520101'
  and assets_fv='0' and assets_stages='0' and exposure='0' and financial_instruments='0'
