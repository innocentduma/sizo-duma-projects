select
    exposure_id,
    counterparty_id,
    nullif(trim(lei), '') as lei,
    upper(trim(country)) as country,
    trim(sector) as sector,
    upper(trim(currency)) as currency,
    exposure_eur::numeric(20, 2) as exposure_eur,
    limit_eur::numeric(20, 2) as limit_eur,
    pd::numeric(12, 8) as pd,
    lgd::numeric(12, 8) as lgd,
    collateral_eur::numeric(20, 2) as collateral_eur,
    collateral_valuation_date::date as collateral_valuation_date,
    upper(trim(rating)) as rating,
    is_npl::boolean as is_npl,
    source_system,
    as_of_date::date as as_of_date,
    ingestion_run_id
from {{ source('riskdatahub_raw', 'exposures') }}
