# Methodology and control definitions

## Fictional business context

Northbridge Bank PLC is a fictional EU/Irish bank. Its risk and finance teams receive exposure,
counterparty, collateral and rating information from multiple systems. The demonstration
assumes a month-end reporting date of 30 September 2026 and EUR reporting currency.

## Delivery approach

1. **Discover:** identify stakeholders, reports, source systems, definitions, owners and close
   deadlines. Record assumptions and decisions.
2. **Profile:** assess completeness, validity, uniqueness, referential integrity, timeliness and
   distribution; preserve exceptions rather than dropping records silently.
3. **Assess gaps:** compare current and target states, rate impact/effort, assign accountable
   owners and define evidence.
4. **Design:** define canonical entities, data contracts, transformations, lineage and report
   controls before implementation.
5. **Build:** ingest immutable snapshots, standardise data, run rule-based quality checks,
   aggregate risk, reconcile totals and record audit evidence.
6. **Validate:** test deterministic generation, schema, rules, balances, reruns and report
   outputs. Obtain business sign-off in a real delivery.
7. **Operate:** monitor freshness, quality, lineage, issue ageing and close-cycle status; route
   exceptions to named owners.
8. **Improve:** review incidents and quality trends, prioritise remediation and maintain
   change/version history.

## Synthetic portfolio

The generator is deterministic by seed and configurable by exposure and counterparty count. It
injects missing LEIs, duplicated exposure IDs, invalid currencies, negative exposures and stale
collateral dates. All identifiers and data are fictional. The generated `LEI` values begin
`SYNTHETIC-LEI-` and are intentionally not valid LEI codes.
Before defect injection, it writes `data/synthetic/source_control_totals.csv` with each source
system's generated record count and EUR exposure total, plus the seed, requested exposure count
and counterparty count. The run identity prevents a control file from another generated run from
passing reconciliation. These are source-to-report controls, independent of loading and
aggregation, not independent of generation.

## Demonstration rules

| Control | Rule | Severity | Example action |
|---|---|---|---|
| DQ-UNI-001 | Exposure ID unique | High | Quarantine duplicate and investigate source key |
| DQ-COM-001 | LEI populated | High | Route to counterparty data steward |
| DQ-VAL-001 | Currency in EUR/GBP/USD | High | Reject invalid code; do not infer currency |
| DQ-VAL-002 | Rating in approved scale | Medium | Map through governed rating crosswalk |
| DQ-VAL-003 | Exposure non-negative | High | Investigate sign convention and source record |
| DQ-TIM-001 | Collateral valuation not older than 365 days | Medium | Request revaluation or document approved exception |
| DQ-VAL-004 | PD and LGD each between 0 and 1 | High | Reject invalid probability and assign model/data owner |
| REC-EXP-001 | Source exposure total equals grouped report total | High | Block publication and investigate transformation |

Rules in a real bank require business-approved thresholds, materiality, scope, exception
handling and data-owner sign-off. The demo threshold is illustrative.

## Metrics

- **Quality score:** `100 × (1 − total rule violations / rows checked)`, rounded to two
  decimals. This simple row-level metric can fall below zero when multiple rules fail per row;
  it is a demonstration metric, not a standard. Interpret alongside rule-specific counts.
- **Reconciliation:** each source system's rounded loaded record count and EUR total is compared
  with its run-identified pre-defect control. The per-source amount difference is
  `loaded total − control total`, expected within EUR 0.01 after both sides are rounded to two
  decimal places. A missing or unexpected source system, count mismatch, stale control identity
  or missing control file fails the overall reconciliation; source-system breaks cannot net
  against each other.
- **Ledger-break demonstration:** `--ledger-break` adds EUR 100,000 to the FINANCE_GL control
  total, simulating that control disagreeing with FINANCE_GL loaded data and blocking publication.
- **Default defects:** since controls are written before defect injection, the default
  defect-injected run is expected to fail reconciliation as well as quality. At seed 239 and
  5,000 exposures, its reconciliation variance is -6839792.00; use `--no-defects` for the READY
  demonstration.
- **Lineage coverage:** number of report fields with a documented mapping / total mapped
  report fields. The static mapping file currently reports full documentation coverage, not
  runtime catalog completeness.
- **Expected loss:** `exposure × PD × LGD` as a simple illustrative metric; not a regulatory
  capital or accounting model.

## BCBS 239 framing

The 14 formal principles are represented in the control matrix. Some job-relevant practices,
including remediation, data classification and ownership, support multiple principles and are
recorded as control attributes. The project is not a formal BCBS 239 assessment.

## Data and risk limitations

- Synthetic data has no claim to represent a particular bank's distribution.
- Public supervisory datasets are aggregate/publication data; do not join them to fictional
  granular facilities as if the records were a common population.
- Currency amounts are generated in EUR reporting-equivalent units; the demo does not perform
  foreign-exchange conversion.
- No capital eligibility, risk-weight, liquidity coverage or regulatory template logic is
  certified.
