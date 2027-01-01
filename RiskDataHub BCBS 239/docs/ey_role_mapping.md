# ?entity-EY?canonical_name=EY? FS Technology Consulting - AI and Data: evidence mapping

Role: Data Consultant, Risk and Finance, Senior Consultant/Manager, Dublin.
Requisition 1726157. Project: RiskDataHub BCBS 239.

| Requirement | Evidence in this repo | Honest gap |
|---|---|---|
| Advanced SQL (must) | PostgreSQL 15 raw/staging/mart/audit schemas; EBA source-to-mart reconciliation SQL; locked-total controls REC-EBA-OWN/SOV/CRE-001 | Oracle, SQL Server, MySQL not used here; SQL is ANSI-portable |
| Python (must) | Pipeline, 44 unit tests, Dash dashboard, openpyxl workbook and python-pptx deck generation | R not used |
| Advanced Excel (must) | docs/presentations/RiskDataHub_EBA_202506.xlsx: SUM formulas, variance PASS/FAIL, STA share, conditional formatting, stacked STA/IRB chart | Generated programmatically; no local Excel install to screenshot |
| PowerPoint | docs/presentations/RiskDataHub_BCBS239.pptx: 6 slides, lineage, results, controls, limitations | None material |
| ETL / data pipelines | EBA raw loads tr_cre 648,951 / tr_sov 448,334 / tr_oth 91,277 rows; synthetic pipeline 100,000 exposures, publication gate BLOCKED on quality FAIL | Talend, Informatica, Alteryx not used; dbt + SQL + Python instead |
| Metadata, lineage, governance | dbt docs lineage graph docs/assets/dbt_lineage.png; field_mappings.csv 20+ mappings; BCBS 239 14-principle mapping; SHA-256 source manifest | Collibra, Alation, Informatica catalogues not used; dbt docs is functional analogue, not a claim |
| Data quality | 1,700 synthetic quality issues by rule/severity; dbt 18 data tests, PASS=27; singular locked-total tests | Enterprise DQ tooling not used |
| Risk and finance domain | BCBS 239 aggregation, EBA Transparency 202506 final snapshot, own funds / sovereign / credit STA-IRB, OT aggregate handling, population-break period trend | Not regulatory reporting production; no capital model |
| Cloud Azure | docs/azure_deployment_pattern.md: ADLS Gen2, Data Factory, PostgreSQL Flexible Server, Key Vault, managed identity, Purview, Container Apps; Synapse/Fabric option assessed | Design pattern only, not deployed; no AWS evidence |
| Stakeholder communication | Executive deck, workbook, dashboard with scope/method and unit evidence panels, limitations stated in product | Client-facing delivery not evidenced by portfolio alone |

## Talk track (2 minutes)

Problem: BCBS 239 requires accurate, complete, timely risk aggregation with lineage.
Built: real EBA 202506 data in PostgreSQL, dbt models separate from synthetic portfolio,
reconciliation controls locked to source totals within 0.01 EUR million.
Found: aggregate OT row, population break in Mar/Sep periods, unit verification needed.
Result: dashboard, Excel controls and deck all trace to same mart; publication blocked
when quality gate fails, by design.

## Do not claim

Collibra/Alation/Informatica/Talend/Alteryx hands-on; AWS/Azure production;
Oracle/SQL Server; R; regulatory submission experience from this project.
