# Executive summary — RiskDataHub

## Decision context

Northbridge Bank PLC is a fictional bank in this portfolio scenario. Fragmented identifiers,
manual controls and incomplete lineage can make risk reporting hard to aggregate, reconcile and
explain. RiskDataHub demonstrates a target approach to improve traceability and control evidence.

## Proposed response

- Capture source snapshots and preserve source/run metadata.
- Establish a conformed counterparty/exposure model.
- Define critical data elements and risk-tiered quality controls.
- Aggregate across counterparty, country and sector.
- Reconcile source totals to report totals before publication.
- Maintain field-level lineage, control ownership and remediation evidence.

## Demo evidence

- Deterministic generated portfolio and reproducible run ID.
- Deliberate exceptions visible in a quality issue register.
- Counterparty, country and sector aggregate CSVs.
- Reconciliation certificate and audit log.
- Versioned BCBS 239 control and field-lineage mappings.

## Benefits (demonstration hypotheses, not measured client outcomes)

- Clearer ownership and exception routing.
- More repeatable report production and reconciliation.
- Faster impact assessment through field-level lineage.
- Better evidence for control review and audit.

## Key risks and caveats

- Input portfolio and defects are synthetic.
- Public supervisory datasets are not granular source-of-record facilities.
- No production deployment, certified regulatory calculations or independent control testing.
- The proposed PostgreSQL/dbt/orchestration/catalog target needs implementation and validation.

## Recommended next phase

Validate report perimeter, critical data elements, sources, control thresholds and regulatory
interpretations with Risk, Finance, Regulatory Reporting, Data Governance, Technology and
Compliance; then implement a PostgreSQL-backed vertical slice and evidence it end to end.
