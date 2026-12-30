# Illustrative current-to-target gap analysis

All findings below are fictional scenario assumptions, not observations about any actual bank.

| ID | Gap | Severity | Impact | Root-cause hypothesis | Recommendation | Owner | Effort |
|---|---|---|---|---|---|---|---|
| GAP-01 | Fragmented counterparty identifiers | High | Incomplete aggregation | No governed golden record | Establish entity crosswalk and LEI stewardship | Counterparty Data Owner | High |
| GAP-02 | Missing LEIs | High | Reporting/classification risk | Incomplete source capture | Add completeness control and remediation workflow | Data Steward | Medium |
| GAP-03 | Conflicting counterparty names | Medium | Duplicate grouping | Divergent source conventions | Canonical entity and survivorship rules | Data Architect | Medium |
| GAP-04 | Stale collateral valuations | High | Exposure coverage may be misstated | No valuation freshness SLA | Add freshness thresholds by collateral class | Collateral Owner | Medium |
| GAP-05 | Inconsistent risk ratings | High | Risk aggregation inconsistency | Uncontrolled rating crosswalk | Govern rating mappings and version them | Credit Risk | Medium |
| GAP-06 | Spreadsheet-based reconciliations | High | Manual error and weak auditability | No automated control framework | Automate totals, evidence and approvals | Finance Change Lead | High |
| GAP-07 | Incomplete source-to-report lineage | High | Slow impact analysis and audit evidence | Mapping held in personal documents | Maintain versioned column-level mappings | Data Governance | High |
| GAP-08 | Duplicate exposure records | High | Overstatement risk | Unstable business keys | Define source key and deduplication policy | Source System Owner | Medium |
| GAP-09 | Weak reporting timeliness monitoring | Medium | Late management decisions | No freshness SLO | Track source freshness and close milestones | Regulatory Reporting | Medium |
| GAP-10 | No formal quality score or thresholds | Medium | Inconsistent acceptance decisions | Rules not prioritised by criticality | Agree critical data elements and risk tiers | CDO/Data Governance | Medium |
| GAP-11 | Missing control owners | High | Exceptions remain unresolved | RACI not established | Assign accountable owner and escalation route | Programme Sponsor | Low |
| GAP-12 | Incomplete audit trail | High | Cannot reproduce report state | Overwritten files/no run IDs | Immutable run IDs, input hashes and evidence | Platform Owner | Medium |
| GAP-13 | Manual adjustments not traceable | High | Unexplained report movement | Adjustments outside governed workflow | Require reason, approver, before/after and expiry | Finance Controller | Medium |

## Prioritisation

Prioritise critical-element lineage, unique business keys, reconciliations and named control
ownership first. These create the evidence and control framework needed to safely address
lower-priority dashboard enhancements. In a real engagement, confirm materiality, scope,
regulatory applicability, current-state evidence and dependencies with the client.

## RAID log (sample)

| Type | Item | Owner | Action |
|---|---|---|---|
| Risk | Source definitions differ across systems | Data Architect | Run definition workshop and profile fields |
| Assumption | Synthetic portfolio is EUR reporting-equivalent | Product Owner | Confirm or model FX and valuation date |
| Issue | Some generated LEIs are intentionally missing | Data Steward | Demonstrate exception route |
| Dependency | Public EBA file format may change | Ingestion Lead | Pin source version and validate schema |
