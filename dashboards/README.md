# Dashboard specification

The executable baseline emits dashboard-ready CSVs. A BI deployment is a next-phase
integration; no dashboard screenshots are claimed in this repository yet.

Recommended views:

1. **Risk exposure:** total exposure, top counterparties, sector and country concentration.
2. **Data quality:** rule failures, severity, issue ageing and quality trend by run.
3. **Reconciliation:** source/report totals, variance, run status and publication gate.
4. **Collateral:** coverage and valuation freshness.
5. **Governance:** report-line lineage coverage, control ownership and remediation status.

Use the following outputs as the initial source tables:

- `outputs/counterparty_exposure.csv`
- `outputs/country_exposure.csv`
- `outputs/sector_exposure.csv`
- `outputs/quality_issues.csv`
- `outputs/remediation_register.csv`
- `outputs/reconciliation.json`
- `outputs/run_summary.json`

In a real dashboard, apply access controls and confirm definitions with risk/report owners before
publishing any metric.
