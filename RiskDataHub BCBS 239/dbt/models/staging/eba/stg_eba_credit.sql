select period, nsa, lei_code, item, portfolio, amount
from {{ source('eba_raw','eba_credit_source') }}
where period = '{{ var("eba_period","202506") }}'
  and item in ('2520501','2520521','2520531')
  and exposure='0' and status='0' and perf_status='0'
