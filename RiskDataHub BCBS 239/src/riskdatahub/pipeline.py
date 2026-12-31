"""CSV pipeline producing quality, aggregation, reconciliation and lineage artifacts."""

from __future__ import annotations

import csv
import json
import math
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

from riskdatahub.generator import generate_portfolio
from riskdatahub.quality import evaluate_rows

AS_OF_DATE = date(2026, 9, 30)


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows and not fields:
        raise ValueError(f"Cannot infer columns for empty file: {path}")
    columns = fields or list(rows[0])
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _aggregate(rows: list[dict], key: str) -> list[dict]:
    aggregates: dict[str, dict] = defaultdict(lambda: {"exposure_eur": 0.0, "records": 0, "expected_loss_eur": 0.0})
    for row in rows:
        item = aggregates[row[key]]
        exposure = float(row["exposure_eur"])
        item["exposure_eur"] += exposure
        item["records"] += 1
        item["expected_loss_eur"] += exposure * float(row["pd"]) * float(row["lgd"])
    return [
        {key: name, "exposure_eur": round(values["exposure_eur"], 2), "records": values["records"],
         "expected_loss_eur": round(values["expected_loss_eur"], 2)}
        for name, values in sorted(aggregates.items(), key=lambda pair: pair[1]["exposure_eur"], reverse=True)
    ]


def _reconcile_source_totals(
    exposures: list[dict],
    control_rows: list[dict],
    *,
    expected_identity: dict[str, int],
    control_file_exists: bool,
    control_file_errors: list[str],
    tolerance_eur: float,
    ledger_break: bool,
    ledger_break_eur: float,
) -> tuple[list[dict], dict]:
    controls_by_source: dict[str, dict] = {}
    control_structure_valid = bool(control_rows)
    run_identity_matches = bool(control_rows)
    control_errors = list(control_file_errors)
    if control_file_errors:
        control_structure_valid = False
    for row_number, row in enumerate(control_rows, start=2):
        source_system = row.get("source_system")
        if not isinstance(source_system, str) or not source_system.strip():
            control_structure_valid = False
            control_errors.append(
                f"row {row_number}: source_system must be a non-empty string"
            )
            continue
        source_system = source_system.strip()
        if source_system in controls_by_source:
            control_structure_valid = False
            control_errors.append(
                f"row {row_number}: duplicate source_system {source_system!r}"
            )
            continue
        control = {
            "source_system": source_system,
            "record_count": None,
            "amount_total_eur": None,
            "seed": None,
            "exposure_count": None,
            "counterparty_count": None,
        }
        controls_by_source[source_system] = control
        try:
            for identity_field, expected_value in expected_identity.items():
                value = int(row[identity_field])
                control[identity_field] = value
                if value != expected_value:
                    raise ValueError(f"{identity_field} does not match the current run")
        except (KeyError, TypeError, ValueError) as error:
            run_identity_matches = False
            control_errors.append(f"row {row_number}: invalid run identity: {error}")
        try:
            record_count = int(row["record_count"])
            if record_count < 0:
                raise ValueError("must be non-negative")
            control["record_count"] = record_count
        except (KeyError, TypeError, ValueError) as error:
            control_structure_valid = False
            control_errors.append(f"row {row_number}: invalid record_count: {error}")
        try:
            amount_total = float(row["amount_total_eur"])
            if not math.isfinite(amount_total):
                raise ValueError("must be finite")
            control["amount_total_eur"] = amount_total
        except (KeyError, TypeError, ValueError) as error:
            control_structure_valid = False
            control_errors.append(f"row {row_number}: invalid amount_total_eur: {error}")

    loaded_by_source: dict[str, dict[str, float | int]] = defaultdict(
        lambda: {"record_count": 0, "amount_total_eur": 0.0}
    )
    for row in exposures:
        loaded = loaded_by_source[row["source_system"]]
        loaded["record_count"] += 1
        loaded["amount_total_eur"] += float(row["exposure_eur"])

    if ledger_break and control_file_exists:
        finance_control = controls_by_source.get("FINANCE_GL")
        if finance_control is None:
            finance_control = {
                "source_system": "FINANCE_GL",
                "record_count": 0,
                "amount_total_eur": 0.0,
                **expected_identity,
            }
            controls_by_source["FINANCE_GL"] = finance_control
        if finance_control["amount_total_eur"] is not None:
            finance_control["amount_total_eur"] += ledger_break_eur

    loaded_systems = set(loaded_by_source)
    controlled_systems = set(controls_by_source)
    missing_systems = sorted(controlled_systems - loaded_systems)
    unexpected_systems = sorted(loaded_systems - controlled_systems)
    source_reconciliations = []
    for source_system in sorted(loaded_systems | controlled_systems):
        loaded = loaded_by_source.get(
            source_system, {"record_count": 0, "amount_total_eur": 0.0}
        )
        control = controls_by_source.get(source_system)
        loaded_count = int(loaded["record_count"])
        loaded_amount = round(float(loaded["amount_total_eur"]), 2)
        control_count = (
            control["record_count"]
            if control is not None and control["record_count"] is not None
            else None
        )
        control_amount = (
            round(control["amount_total_eur"], 2)
            if control is not None and control["amount_total_eur"] is not None
            else None
        )
        amount_variance = (
            round(loaded_amount - control_amount, 2) if control_amount is not None else None
        )
        count_matches = control_count == loaded_count
        amount_matches = (
            amount_variance is not None and abs(amount_variance) <= tolerance_eur
        )
        source_reconciliations.append(
            {
                "source_system": source_system,
                "control_record_count": control_count,
                "loaded_record_count": loaded_count,
                "control_total_eur": control_amount,
                "loaded_total_eur": loaded_amount,
                "amount_variance_eur": amount_variance,
                "record_count_matches": count_matches,
                "status": (
                    "PASS"
                    if control_file_exists
                    and run_identity_matches
                    and control_structure_valid
                    and count_matches
                    and amount_matches
                    else "FAIL"
                ),
            }
        )
    passed = (
        control_file_exists
        and run_identity_matches
        and control_structure_valid
        and not missing_systems
        and not unexpected_systems
        and all(item["status"] == "PASS" for item in source_reconciliations)
    )
    return source_reconciliations, {
        "control_file_status": "PRESENT" if control_file_exists else "MISSING",
        "run_identity_status": "PASS" if run_identity_matches else "FAIL",
        "missing_source_systems": missing_systems,
        "unexpected_source_systems": unexpected_systems,
        "control_errors": control_errors,
        "source_reconciliations": source_reconciliations,
        "status": "PASS" if passed else "FAIL",
    }


def _read_control_csv(path: Path) -> tuple[list[dict], list[str]]:
    required_columns = {
        "source_system",
        "record_count",
        "amount_total_eur",
        "seed",
        "exposure_count",
        "counterparty_count",
    }
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return [], ["control file has no CSV header"]
        missing_columns = sorted(required_columns - set(reader.fieldnames))
        errors = (
            [f"control file is missing required columns: {', '.join(missing_columns)}"]
            if missing_columns
            else []
        )
        return list(reader), errors


def _lineage_coverage(project_root: Path) -> float:
    mappings = read_csv(project_root / "docs" / "lineage" / "field_mappings.csv")
    if not mappings:
        return 0.0
    documented = sum(
        bool(row.get("source_dataset") and row.get("source_field") and row.get("transformation"))
        for row in mappings
    )
    return round(100 * documented / len(mappings), 2)


def run_pipeline(
    output_dir: Path,
    exposure_count: int = 100_000,
    counterparty_count: int = 20_000,
    seed: int = 239,
    inject_defects: bool = True,
    ledger_break: bool = False,
    ledger_break_eur: float = 100_000.0,
) -> dict:
    started = time.monotonic()
    project_root = Path(__file__).resolve().parents[2]
    quality_config = json.loads((project_root / "config" / "quality_rules.json").read_text(encoding="utf-8"))
    data_dir = output_dir.parent / "data" / "synthetic"
    counterparty_path, exposure_path = generate_portfolio(
        data_dir, exposure_count, counterparty_count, seed, inject_defects
    )
    exposures = read_csv(exposure_path)
    control_path = data_dir / "source_control_totals.csv"
    control_file_exists = control_path.is_file()
    control_rows, control_file_errors = (
        _read_control_csv(control_path) if control_file_exists else ([], [])
    )
    quality_issues, quality_summary = evaluate_rows(
        exposures,
        AS_OF_DATE,
        max_collateral_age_days=quality_config["collateral_max_age_days"],
        gate_threshold_pct=quality_config["quality_score_gate_pct"],
    )
    if quality_issues:
        write_csv(output_dir / "quality_issues.csv", quality_issues)
    else:
        write_csv(output_dir / "quality_issues.csv", [], ["issue_id", "record_id", "rule_id", "severity", "field", "detail", "status", "owner"])
    remediation = [
        {
            "issue_id": issue["issue_id"],
            "record_id": issue["record_id"],
            "rule_id": issue["rule_id"],
            "severity": issue["severity"],
            "owner": issue["owner"],
            "status": issue["status"],
            "target_sla_business_days": 1 if issue["severity"] == "HIGH" else 5,
            "next_action": "Investigate source and record approved correction",
        }
        for issue in quality_issues
    ]
    write_csv(
        output_dir / "remediation_register.csv",
        remediation,
        ["issue_id", "record_id", "rule_id", "severity", "owner", "status", "target_sla_business_days", "next_action"],
    )

    total_source = sum(float(row["exposure_eur"]) for row in exposures)
    source_reconciliations, source_reconciliation = _reconcile_source_totals(
        exposures,
        control_rows,
        expected_identity={
            "seed": seed,
            "exposure_count": exposure_count,
            "counterparty_count": counterparty_count,
        },
        control_file_exists=control_file_exists,
        control_file_errors=control_file_errors,
        tolerance_eur=quality_config["reconciliation_tolerance_eur"],
        ledger_break=ledger_break,
        ledger_break_eur=ledger_break_eur,
    )
    control_total = sum(
        item["control_total_eur"]
        for item in source_reconciliations
        if item["control_total_eur"] is not None
    )
    counterparty_rows = _aggregate(exposures, "counterparty_id")
    country_rows = _aggregate(exposures, "country")
    sector_rows = _aggregate(exposures, "sector")
    report_total = sum(row["exposure_eur"] for row in counterparty_rows)
    variance = round(report_total - control_total, 2)
    reconciliation = {
        "control_id": "REC-EXP-001",
        "source_total_eur": round(total_source, 2),
        "control_total_eur": round(control_total, 2),
        "ledger_break_applied": ledger_break,
        "ledger_break_eur": ledger_break_eur if ledger_break else 0.0,
        "report_total_eur": round(report_total, 2),
        "variance_eur": variance,
        "status": (
            "PASS"
            if source_reconciliation["status"] == "PASS"
            and abs(variance) <= quality_config["reconciliation_tolerance_eur"]
            else "FAIL"
        ),
        "records_in": len(exposures),
        "records_out": sum(row["records"] for row in counterparty_rows),
        "control_file_status": source_reconciliation["control_file_status"],
        "run_identity_status": source_reconciliation["run_identity_status"],
        "missing_source_systems": source_reconciliation["missing_source_systems"],
        "unexpected_source_systems": source_reconciliation["unexpected_source_systems"],
        "control_errors": source_reconciliation["control_errors"],
        "source_reconciliations": source_reconciliations,
    }

    write_csv(output_dir / "counterparty_exposure.csv", counterparty_rows)
    write_csv(output_dir / "country_exposure.csv", country_rows)
    write_csv(output_dir / "sector_exposure.csv", sector_rows)
    write_csv(output_dir / "top_counterparties.csv", counterparty_rows[:10])
    write_csv(output_dir / "collateral_coverage.csv", [
        {
            "metric": "gross_exposure_eur",
            "value": round(sum(float(row["exposure_eur"]) for row in exposures), 2),
        },
        {
            "metric": "collateral_eur",
            "value": round(sum(float(row["collateral_eur"]) for row in exposures), 2),
        },
    ])
    with (output_dir / "reconciliation.json").open("w", encoding="utf-8") as handle:
        json.dump(reconciliation, handle, indent=2)

    run_id = datetime.now(timezone.utc).strftime("RUN-%Y%m%dT%H%M%SZ")
    publication_status = (
        "READY"
        if quality_summary["gate"] == "PASS" and reconciliation["status"] == "PASS"
        else "BLOCKED"
    )
    summary = {
        "project": "RiskDataHub",
        "run_id": run_id,
        "as_of_date": AS_OF_DATE.isoformat(),
        "data_classification": "SYNTHETIC DEMONSTRATION DATA",
        "seed": seed,
        "exposure_count": len(exposures),
        "counterparty_count": len(read_csv(counterparty_path)),
        "gross_exposure_eur": round(total_source, 2),
        "quality": quality_summary,
        "reconciliation": reconciliation,
        "lineage_coverage_pct": _lineage_coverage(project_root),
        "publication_status": publication_status,
        "duration_seconds": round(time.monotonic() - started, 3),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "run_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    with (output_dir / "source_to_report_certificate.json").open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "run_id": run_id,
                "report": "counterparty_exposure.csv",
                "source": "data/synthetic/exposures.csv",
                "input_rows": len(exposures),
                "output_rows": sum(row["records"] for row in counterparty_rows),
                "reconciliation_control_id": reconciliation["control_id"],
                "reconciliation_status": reconciliation["status"],
                "quality_gate": quality_summary["gate"],
                "publication_status": publication_status,
                "lineage_reference": "docs/lineage/field_mappings.csv",
                "classification": "SYNTHETIC DEMONSTRATION DATA",
            },
            handle,
            indent=2,
        )
    with (output_dir / "audit_log.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"run_id": run_id, "event": "PIPELINE_COMPLETE", "at_utc": datetime.now(timezone.utc).isoformat(), "status": "COMPLETED", "publication_status": publication_status}) + "\n")
    return summary
