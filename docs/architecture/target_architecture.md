# Target architecture and implementation decisions

## Target-state components

| Layer | Candidate | Responsibility |
|---|---|---|
| Sources | Core banking/credit, collateral, finance GL, public references | Authoritative source records and context |
| Ingestion | Python connectors / Airflow | Snapshot capture, schema checks, retries and run IDs |
| Raw | PostgreSQL raw schema or object storage | Immutable source snapshots and provenance |
| Transform | dbt and SQL | Standardisation, conformance, dimensional and aggregate models |
| Quality | Great Expectations plus dbt tests | Rule evaluation, evidence and quality gates |
| Catalogue/lineage | OpenMetadata + OpenLineage/Marquez | Glossary, owners, metadata and runtime lineage |
| Serving | PostgreSQL marts | Risk aggregates, reconciliation and report-ready tables |
| BI | Superset or Power BI | Executive MI, trends and exception views |
| Delivery | GitHub Actions | Unit/integration tests, lint, dependency and secret checks |

## Logical data model

Dimensions: `dim_counterparty`, `dim_date`, `dim_country`, `dim_sector`, `dim_currency`,
`dim_rating`, `dim_source_system`.

Facts: `fct_exposure`, `fct_collateral`, `fct_limit`, `fct_manual_adjustment`,
`fct_quality_result`, `fct_reconciliation`, `fct_remediation`.

Gold/report outputs: `mart_counterparty_exposure`, `mart_sector_concentration`,
`mart_country_concentration`, `mart_collateral_coverage`, `mart_report_line`.

Every fact should carry a source key, source system, reporting date, ingestion/run ID and
versioned provenance. The present executable baseline is CSV-based; this model is the migration
target rather than an implemented database schema.

## Security and operations

Target deployment should use least-privilege service accounts, secret management outside Git,
private network boundaries, encryption in transit/at rest, retention controls, audit logs,
segregation of duties, controlled manual adjustments and tested recovery. Public and synthetic
demo files do not establish production-grade security.

## Trade-offs and phases

The no-dependency CSV implementation makes the demo reproducible in a clean Python environment
and keeps its controls inspectable. It is not a substitute for a database, orchestration
platform or catalog. A delivery roadmap is:

1. Add PostgreSQL loading and constraints, retaining input snapshots.
2. Add dbt staging/marts and schema/unit tests.
3. Add Airflow orchestration, run metadata, retries and close-cycle controls.
4. Publish lineage events and glossary into OpenMetadata.
5. Add Superset dashboard, role-based access and operational deployment.
6. Validate all regulatory mappings with domain owners and qualified compliance SMEs.
