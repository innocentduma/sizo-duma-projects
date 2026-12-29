# Interview demo and talking points

## Five-minute walkthrough

1. **Context (30s):** introduce a fictional bank and the risk-data aggregation problem.
2. **Run (45s):** show the reproducible command, seed and run ID.
3. **Controls (60s):** inspect quality exceptions and explain why broken data is visible rather
   than silently discarded.
4. **Reporting (60s):** show counterparty/country/sector aggregation and total reconciliation.
5. **Lineage (60s):** select a report field in `field_mappings.csv`, then show its control and
   evidence mapping in the BCBS 239 matrix.
6. **Consulting handoff (45s):** discuss assumptions, limitations, gap priorities and target
   architecture.

## 15-minute deep dive

- 2 min: business outcome, reporting perimeter and stakeholder requirements
- 3 min: source model, grain, identifiers and public/synthetic data provenance
- 3 min: rules, threshold caveats, remediation and reconciliation
- 3 min: lineage, control ownership and BCBS 239 mapping
- 2 min: architecture trade-offs and operational resilience
- 2 min: roadmap, governance questions and what would be validated with a client

## Interview-safe wording

“I built a reproducible portfolio demonstration of a BCBS 239-oriented risk data lifecycle.
It uses deterministic synthetic banking records and public-source documentation. The project
shows quality controls, aggregation, reconciliation, lineage and consulting artefacts. It is
not production-certified or a claim that I implemented a bank's regulatory reporting system.”
