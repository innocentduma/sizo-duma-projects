# Stakeholder requirements and workshop pack

## Stakeholders and illustrative RACI

| Deliverable/activity | Risk | Finance | Data Governance | IT/Data Engineering | Regulatory Reporting |
|---|---|---|---|---|---|
| Risk definitions | A/R | C | C | I | C |
| Source-to-report mapping | C | C | A | R | R |
| Quality thresholds | A | C | R | C | C |
| Platform and pipeline | C | C | C | A/R | I |
| Report acceptance | A | A | C | C | R |
| Issue remediation | A/R | R | C | R | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Confirm actual accountabilities
with stakeholders; this is a starter model only.

## 90-minute workshop agenda

1. Outcomes and reporting perimeter (10 min)
2. Current-state sources, interfaces and data owners (15 min)
3. Critical data elements, business definitions and grain (20 min)
4. Quality controls, tolerances and exceptions (15 min)
5. Report lineage, reconciliation and sign-off (15 min)
6. Risks, dependencies, decisions and next actions (15 min)

## Interview prompts

- Which reports and decisions depend on this data, and who signs them off?
- What is the authoritative source for exposure, counterparty, collateral and rating?
- What does “exposure” mean at each source and report grain?
- Which data elements are critical, and what is an acceptable threshold?
- How are breaks identified, assigned, escalated and closed?
- What is the cut-off, freshness target and recovery process for month-end?
- Can a report number be traced to source records and transformation logic?
- How are manual adjustments approved, expired and evidenced?
- Which Basel/ECB/PRA/CBI requirements are in scope for the specific entity?
- What changes must be supportable in stress or ad-hoc reporting?

## Starter user stories

- As a Risk Manager, I can see counterparty and sector concentrations by reporting date so I
  can investigate material concentrations.
- As a Data Steward, I can view exceptions with rule, severity, owner and status so I can
  coordinate remediation.
- As a Regulatory Reporting Analyst, I can trace a report line to source fields and
  transformations so I can evidence its derivation.
- As a Finance Controller, I can compare source and report totals and block publication when
  the agreed tolerance is breached.
- As an Auditor, I can reproduce a run from its ID, input snapshot and versioned rules.

## Acceptance criteria examples

- Every report field in scope has a named business definition and owner.
- Every high-criticality field has a documented source, transformation and quality control.
- Failed critical reconciliations prevent publication, with evidence and an assigned owner.
- Rerunning the same input snapshot and code version produces the same result.
- Exceptions remain queryable after remediation and carry a status history.
