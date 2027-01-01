# ?entity-Azure?canonical_name=Azure? deployment pattern: RiskDataHub BCBS 239

Status: design pattern, not deployed. No ?entity-Azure?canonical_name=Azure? subscription evidence claimed.
Reference: ?entity-Azure?canonical_name=Azure? Data Engineering Cookbook, 2nd edition (Venkatesan, Osama):
ADLS Gen2 ch.1-2, Data Factory ch.3-4, ?entity-Azure?canonical_name=Azure? SQL ch.5-6, Databricks ch.7,
Synapse ch.8-12, monitoring and Purview lineage ch.11-13.

## Decision

Option A (recommended): lift PostgreSQL to ?entity-Azure?canonical_name=Azure? Database for PostgreSQL
Flexible Server. Existing SQL, dbt-postgres models and locked-total tests
run unchanged. Lowest migration risk, controls preserved.

Option B (cookbook-native): ADLS Gen2 + Synapse serverless/dedicated SQL pool
or Microsoft Fabric Warehouse. Requires T-SQL rewrite, distribution design,
DWU cost management and revalidation of every control. Justified only at
warehouse scale or where client standard is Fabric/Power BI.

## Mapping: local to ?entity-Azure?canonical_name=Azure? (Option A)

| Local today | ?entity-Azure?canonical_name=Azure? service | Notes |
|---|---|---|
| EBA CSV files + SHA-256 manifest | ADLS Gen2 landing container, immutable/raw zone | Lifecycle policy to cool/archive; hash verified on ingest |
| Python load scripts | ?entity-Azure?canonical_name=Azure? Data Factory copy activity or Container Apps job | ADF for scheduled copy; job for existing Python, less rewrite |
| PostgreSQL 15 raw/staging/mart/audit | Azure Database for PostgreSQL Flexible Server | Same schemas; private access VNet, TLS required |
| dbt Core local | dbt in Container Apps job / ?entity-Azure?canonical_name=Azure? DevOps or GitHub Actions runner | profiles.yml from Key Vault secret reference, never in git |
| DBT_PG_PASSWORD env var | Key Vault + managed identity | No passwords in code, pipeline variables masked |
| Dash dashboard local 8050 | ?entity-Azure?canonical_name=Azure? Container Apps, scale to zero | Managed identity read-only DB role |
| Excel / PowerPoint artefacts | ADLS curated zone + Power BI optional | Workbook remains formula control evidence |
| audit.pipeline_run, quality_issue | Same tables + Log Analytics / Azure Monitor alerts | Alert on gate FAIL / publication BLOCKED |
| dbt lineage graph, field_mappings.csv | Microsoft Purview catalogue and lineage | Scan ADLS + PostgreSQL; dbt manifest as lineage source |
| GitHub repo | GitHub + Bicep IaC in infra/ | Resource group per environment: dev, prod |

## Security and governance

- Microsoft Entra authentication, managed identities between ADF, Container
  Apps, Key Vault, ADLS and PostgreSQL where supported.
- Private endpoints for PostgreSQL, ADLS, Key Vault; public network access off
  in prod. Firewall allow-list only in dev.
- RBAC least privilege: ingestion identity write raw only; dbt identity write
  staging/mart; dashboard identity read mart only; no shared postgres admin.
- Tags on every resource: project, environment, owner, cost-centre
  (cookbook ch.13 tagging recipe).
- Purview classification: EBA public data vs synthetic data labelled separate;
  never combined, enforced by separate schemas and containers.

## Cost guardrails

- Flexible Server burstable tier for dev, stop/start schedule; storage sized
  to data, not dedicated SQL pool DWUs running idle.
- Container Apps scale to zero; ADF only on schedule, no always-on IR unless
  on-prem source requires self-hosted integration runtime (cookbook ch.4).
- Budget alert on resource group; auto-pause lesson from Synapse dedicated
  pool recipe ch.12 applied as stop schedule.
- Delete dev resource group after demo; IaC recreates it.

## Deployment sequence

1. Bicep: resource group, ADLS Gen2, Key Vault, PostgreSQL Flexible Server,
   Container Apps environment, Log Analytics, budget alert.
2. Upload EBA CSVs to landing, verify SHA-256 against manifest.
3. Run load SQL / ADF copy into raw; row counts tr_cre 648,951,
   tr_sov 448,334, tr_oth 91,277.
4. dbt build in job runner; expect PASS=27, singular tests
   REC-EBA-OWN-001 / SOV-001 / CRE-001 within 0.01 EUR million.
5. Deploy dashboard container; verify FR filter, OT excluded from map, reset.
6. Purview scan; publish lineage; Azure Monitor alert test on gate FAIL.
7. Rollback: redeploy previous container image; database point-in-time
   restore; landing zone immutable so source replay always possible.

## Interview line

Local proof first, controls locked, then lift to managed PostgreSQL with
ADLS landing, Key Vault, managed identity and Purview lineage. Synapse or
Fabric only if scale or client standard demands T-SQL replatform, with full
control revalidation. Design only until deployed and totals re-verified.
