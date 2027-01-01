-- REC-EBA-OWN-001 / REC-EBA-SOV-001: locked totals, tolerance 0.01
select * from (
  select sum(own_funds_eur_million) as v, 2057348.18 as expected from {{ ref('mart_eba_own_funds_by_nsa') }}
  union all select sum(sovereign_direct_exposure_eur_million), 4014760.6529 from {{ ref('mart_eba_sovereign_by_nsa') }}
) t where abs(v - expected) > 0.01
