select
    as_of_date,
    counterparty_id,
    sum(exposure_eur) as exposure_eur,
    count(*) as exposure_count,
    sum(exposure_eur * pd * lgd) as expected_loss_eur,
    max(ingestion_run_id) as ingestion_run_id
from {{ ref('stg_exposures') }}
group by as_of_date, counterparty_id
