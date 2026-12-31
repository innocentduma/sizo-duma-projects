# BCBS 239 principles mapping

## Scope and status language

RiskDataHub is a portfolio implementation demonstrating selected BCBS 239
principles on synthetic data, with real EBA supervisory aggregates reported
separately. It is not a bank, not a compliance claim and not a supervisory
self-assessment. This document uses *demonstrates* and *evidences*, never
*complies with* or *satisfies* BCBS 239.

Principle headings below follow the Basel Committee paper
*Principles for effective risk data aggregation and risk reporting*
(BCBS 239, January 2013). Requirement summaries are paraphrases in this
project's own words. For authoritative wording see the
[official BIS publication](https://www.bis.org/publ/bcbs239.htm).

Official grouping: principles 1-2 overarching governance and infrastructure,
3-6 risk data aggregation capabilities, 7-11 risk reporting practices,
12-14 supervisory review, tools and cooperation.

Status values used in the table:

- **Proved**: executable evidence in this repository demonstrates the
  capability at portfolio scale, with a test that fails when it breaks.
- **Partly proved**: some executable or documentary evidence exists, but a
  material part of the principle is absent.
- **Not proved**: no evidence in this repository.
- **Not applicable**: the principle is addressed to supervisors, not to a
  portfolio implementation.

## Mapping

| Principle | Requirement paraphrased | Evidence in this repository | Status | Gap and what would close it |
|---|---|---|---|---|
| 1 Governance | Risk data aggregation and reporting sit under strong governance arrangements with accountable owners | `governance/bcbs239_control_matrix.csv` names control, system, data and issue owners per control; locked specifications and a publication gate in `src/riskdatahub/pipeline.py` block release on control failure; `docs/gap_analysis.md` records ownership gaps | Partly proved | Owners are role labels in a demonstration, not an accountable governance structure. Closing this needs named accountable executives, a RACI in operation and evidence of challenge and sign-off |
| 2 Data architecture and IT infrastructure | Architecture and infrastructure support aggregation and reporting in normal conditions and in stress | `docs/architecture/target_architecture.md`; column-level lineage in `docs/lineage/field_mappings.csv` (22 mappings) with lineage coverage reported per run; SQLite persistence and deterministic generation in `src/riskdatahub/generator.py` and `src/riskdatahub/pipeline.py`; test `test_control_matrix_and_lineage_are_reviewable` | Partly proved | Single-machine Python and SQLite at demonstration scale, no stress or crisis-volume evidence. Closing this needs volume and resilience testing on production-grade infrastructure |
| 3 Accuracy and integrity | Aggregated risk data is accurate and reliable, largely automated, with controls that detect error | Per-source source-to-report control `REC-EXP-001` in `src/riskdatahub/pipeline.py`, tolerance EUR 0.01 in `config/quality_rules.json`; malformed, duplicate, stale or missing controls block publication; quality rules DQ-UNI-001, DQ-COM-001, DQ-VAL-001 to DQ-VAL-004, DQ-TIM-001; tests `test_altered_amount_in_one_source_blocks_reconciliation`, `test_offsetting_amount_changes_across_sources_do_not_net_out`, `test_missing_control_file_blocks_publication`, `test_nan_control_amount_blocks_with_reason`, `test_ledger_break_blocks_publication`; EBA controls `REC-EBA-OWN-001` and `REC-EBA-SOV-001` in `src/riskdatahub/eba.py` | Proved | Proved at portfolio scale only. Controls are source-to-report, independent of loading and aggregation, not independent of generation and not a fully independent ledger |
| 4 Completeness | All material risk data is captured, across entities and risk types | Missing and unexpected source systems block publication; per-source record counts reconciled; EBA aggregate row counted separately from named banks; tests `test_losing_all_rows_from_a_source_blocks_and_reports_missing_system`, `test_unexpected_loaded_source_system_blocks_publication`, `test_aggregate_row_is_counted_separately_from_named_banks`, `test_quality_detects_required_failure_types` | Proved | Proved for the source systems and EBA population in scope. A bank would need a materiality assessment across all entities, portfolios and risk types, which synthetic scope cannot evidence |
| 5 Timeliness | Aggregation is timely enough for reporting needs, including in stress | Run duration and as-of date recorded per run in `outputs/run_summary.json`; collateral freshness rule DQ-TIM-001 with `collateral_max_age_days` 365 in `config/quality_rules.json` | Partly proved | No reporting SLA, no scheduling, no stress timeliness evidence. Closing this needs defined cut-offs, measured run times against them and escalation on breach |
| 6 Adaptability | Aggregation adapts to changing internal needs and ad-hoc supervisory requests | Parameterised runs: `--exposures`, `--counterparties`, `--seed`, `--no-defects`, `--ledger-break` in `src/riskdatahub/cli.py`; defect injection demonstrates control response; test `test_generation_is_deterministic`, `test_invalid_generation_size_is_rejected` | Partly proved | Parameters vary size and defects, not risk dimensions or new reporting cuts. Closing this needs ad-hoc aggregation across new dimensions without code change, evidenced under time pressure |
| 7 Accuracy | Risk reports are accurate and reconciled to source | Publication gate: reports publish only when `REC-EXP-001` passes, certificate in `outputs/source_to_report_certificate.json`, reconciliation in `outputs/reconciliation.json`; default defects block at documented variance; tests `test_pipeline_reports_reconcile_and_persist_artifacts`, `test_default_defects_fail_reconciliation_at_documented_variance`, `test_per_source_tolerance_rounding_boundary` | Partly proved | Accuracy is gated for the synthetic exposure report and two EBA aggregates. No report inventory, no accuracy evidence across a reporting suite |
| 8 Comprehensiveness | Reports cover all material risk areas, exposures and concentrations | Synthetic reports by counterparty, sector, country and collateral in `outputs/`; real EBA own funds and sovereign exposure reported separately in `data/derived/`; see EBA evidence section below | Partly proved | One synthetic portfolio plus two EBA aggregates is not comprehensive risk coverage. Closing this needs a material risk inventory mapped to reports |
| 9 Clarity and usefulness | Reports are clear, concise and useful for decision making | `outputs/run_summary.json` headline metrics, README quickstart and reviewer reference, `docs/methodology.md`, `docs/presentations/executive_summary.md`, `dashboards/README.md` | Partly proved | No user testing, no decision-use evidence, dashboards are documented rather than deployed. Closing this needs recipient feedback and evidenced use in decisions |
| 10 Frequency | Reporting frequency matches risk and decision needs | None. Runs are manual | Not proved | Closing this needs a reporting calendar, scheduled runs and frequency rationale by report |
| 11 Distribution | Reports reach authorised recipients securely and on time | None. Outputs are local files | Not proved | Closing this needs access-controlled distribution, recipient lists and delivery evidence |
| 12 Review | Supervisors review bank aggregation and reporting capability | Not applicable: addressed to supervisors. The control matrix row BCBS-REV-01 records the theme for discussion only | Not applicable | A portfolio cannot evidence supervisory review |
| 13 Remedial actions and supervisory measures | Supervisors require remediation where capability is weak | Not applicable: addressed to supervisors. `outputs/remediation_register.csv` and matrix row BCBS-REMED-01 demonstrate issue tracking mechanics only | Not applicable | Supervisory measures cannot be evidenced by the supervised party's demonstration |
| 14 Home/host cooperation | Home and host supervisors cooperate on aggregation oversight | Not applicable: addressed to supervisors. Matrix row BCBS-SUP-01 records the theme for discussion only | Not applicable | Cross-border supervisory cooperation is outside any single implementation |

## How to reproduce the evidence

From the repository root, after installing dependencies:

```powershell
python -m unittest discover -s tests
python -m riskdatahub.cli run --exposures 5000 --counterparties 1000 --seed 239 --no-defects
python -m riskdatahub.cli run --exposures 5000 --counterparties 1000 --seed 239 --ledger-break
python -m riskdatahub.cli fetch-eba
python -m riskdatahub.cli eba --period 202506
```

Expected: 33 tests pass. Clean synthetic run reports gross exposure
12541876992.0, variance 0.0, lineage coverage 100.0 and publication status
READY. The ledger-break run blocks publication with variance -100000.0.
Default defect injection blocks at variance -6839792.0.

## Real-world EBA evidence

Source: EBA EU-wide Transparency Exercise 2025, period 202506, reported
separately from synthetic data and never mixed with it. Definitions and
provenance are documented in `docs/data_sources.md`; raw files are
downloaded by `fetch-eba`, SHA-256 pinned in `data/public_manifest.json`
and not stored in Git.

- Population: 119 named banks across 25 countries, plus one separately
  reported "All Other banks" aggregate (NSA code OT). The aggregate contains
  additional banks and is counted separately, never as a 120th bank.
- Unit: EUR million. Evidence chain: the EBA individual-results PDF for
  Eurobank (LEI JEUVK5RWVJEN8W0C9M24) is headed "(mln EUR, %)" and shows
  own funds 10,132 for period 202506, item 2520101; the CSV amount for the
  same bank, item and period is 10132.42478735, confirming the unrounded
  CSV value is in EUR million.
- Own funds, item 2520101: total 2057348.18 EUR million, control
  `REC-EBA-OWN-001` PASS, variance 0.0.
- Sovereign direct exposure, item 2520810, Maturity code 8 (total):
  4014760.6529 EUR million, control `REC-EBA-SOV-001` PASS, variance 0.0,
  2311 bank-country cells checked, zero maturity reconciliation breaks.
- Sovereign numeric Country codes are decoded from the downloaded
  `TR_Metadata.xlsx` Country sheet: 44 codes decoded, 0 undecoded.
  An undecoded code or missing metadata blocks publication; see tests
  `test_undecoded_country_code_blocks_publication` and
  `test_missing_country_metadata_blocks_with_fetch_instruction`.
- Documentation provenance: `TR_Metadata.xlsx`, `SDD.xlsx` and the CSV and
  tools guide are downloaded by `fetch-eba` and hash-verified; a hash
  mismatch blocks the download, see test
  `test_documentation_hash_mismatch_blocks_download`.
- The EBA has discontinued the transparency exercise from June 2025, so
  period 202506 is the final reference date in this dataset and figures
  will not update.

Derived artifacts: `data/derived/eba_202506_summary.json`,
`data/derived/own_funds_by_nsa_202506.csv`,
`data/derived/sovereign_by_nsa_202506.csv`.

## Limitations

- Controls are source-to-report: independent of loading and aggregation,
  not independent of generation, and not a fully independent ledger.
- Synthetic account-level data; single-machine Python and SQLite scale.
  No volume, resilience or stress evidence.
- No scheduling, reporting SLA, distribution mechanism or operating
  governance structure; principles 10 and 11 are not proved.
- EBA figures are public supervisory aggregates at bank level, not
  account-level risk data, and evidence aggregation control mechanics
  rather than a bank's internal capability.
- The control matrix in `governance/bcbs239_control_matrix.csv` is a
  demonstration register with illustrative owners and SLAs, not an
  assessment of any institution.
