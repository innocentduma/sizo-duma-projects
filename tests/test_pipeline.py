from __future__ import annotations

import tempfile
import unittest
import csv
import json
from decimal import Decimal
from datetime import date
from pathlib import Path
from unittest.mock import patch

from riskdatahub.generator import generate_portfolio
from riskdatahub.pipeline import read_csv, run_pipeline
from riskdatahub.public_sources import ingest_public_csv
from riskdatahub.quality import evaluate_rows


def _write_rows(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class RiskDataHubTests(unittest.TestCase):
    def run_pipeline_with_generated_file_mutation(
        self,
        root: Path,
        mutate_data_dir,
        *,
        exposure_count: int = 500,
        counterparty_count: int = 100,
        seed: int = 17,
        inject_defects: bool = False,
    ) -> dict:
        real_generate_portfolio = generate_portfolio

        def generate_then_mutate(*args, **kwargs):
            paths = real_generate_portfolio(*args, **kwargs)
            mutate_data_dir(paths[1].parent)
            return paths

        with patch("riskdatahub.pipeline.generate_portfolio", side_effect=generate_then_mutate):
            return run_pipeline(
                root / "outputs",
                exposure_count,
                counterparty_count,
                seed,
                inject_defects,
            )

    def test_generation_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            _, file_a = generate_portfolio(Path(first), 100, 20, 42)
            _, file_b = generate_portfolio(Path(second), 100, 20, 42)
            self.assertEqual(file_a.read_bytes(), file_b.read_bytes())

    def test_quality_detects_required_failure_types(self) -> None:
        row = {
            "exposure_id": "X1",
            "counterparty_id": "C1",
            "lei": "",
            "country": "IE",
            "sector": "Financials",
            "currency": "XXX",
            "exposure_eur": "-10",
            "limit_eur": "100",
            "pd": "0.1",
            "lgd": "0.5",
            "collateral_eur": "0",
            "collateral_valuation_date": "2024-01-01",
            "rating": "AAA",
            "is_npl": "false",
            "source_system": "TEST",
            "as_of_date": "2026-09-30",
        }
        issues, result = evaluate_rows([row], date(2026, 9, 30))
        rules = {issue["rule_id"] for issue in issues}
        self.assertTrue({"DQ-COM-001", "DQ-VAL-001", "DQ-VAL-003", "DQ-TIM-001"} <= rules)
        self.assertEqual(result["gate"], "FAIL")

    def test_pipeline_reports_reconcile_and_persist_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            summary = run_pipeline(root_path / "outputs", 500, 100, 17)
            self.assertEqual(summary["reconciliation"]["status"], "FAIL")
            self.assertEqual(summary["reconciliation"]["records_in"], 500)
            self.assertTrue((root_path / "outputs" / "run_summary.json").exists())
            self.assertTrue((root_path / "outputs" / "quality_issues.csv").exists())
            self.assertTrue((root_path / "outputs" / "remediation_register.csv").exists())
            self.assertTrue((root_path / "outputs" / "source_to_report_certificate.json").exists())
            self.assertEqual(summary["publication_status"], "BLOCKED")
            self.assertEqual(summary["lineage_coverage_pct"], 100)

    def test_losing_all_rows_from_a_source_blocks_and_reports_missing_system(self) -> None:
        def lose_source_rows(data_dir: Path) -> None:
            path = data_dir / "exposures.csv"
            rows = read_csv(path)
            _write_rows(path, [row for row in rows if row["source_system"] != "TREASURY"])

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(Path(root), lose_source_rows)
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertIn("TREASURY", summary["reconciliation"]["missing_source_systems"])

    def test_unexpected_loaded_source_system_blocks_publication(self) -> None:
        def add_unexpected_source(data_dir: Path) -> None:
            path = data_dir / "exposures.csv"
            rows = read_csv(path)
            rows[0]["source_system"] = "UNEXPECTED"
            _write_rows(path, rows)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(
                Path(root), add_unexpected_source
            )
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertIn("UNEXPECTED", summary["reconciliation"]["unexpected_source_systems"])

    def test_altered_amount_in_one_source_blocks_reconciliation(self) -> None:
        def alter_source_amount(data_dir: Path) -> None:
            path = data_dir / "exposures.csv"
            rows = read_csv(path)
            row = next(row for row in rows if row["source_system"] == "CREDIT_CORE")
            row["exposure_eur"] = str(Decimal(row["exposure_eur"]) + Decimal("1.00"))
            _write_rows(path, rows)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(Path(root), alter_source_amount)
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertTrue(
            any(
                item["source_system"] == "CREDIT_CORE" and item["status"] == "FAIL"
                for item in summary["reconciliation"]["source_reconciliations"]
            )
        )

    def test_offsetting_amount_changes_across_sources_do_not_net_out(self) -> None:
        def offset_source_amounts(data_dir: Path) -> None:
            path = data_dir / "exposures.csv"
            rows = read_csv(path)
            first = next(row for row in rows if row["source_system"] == "CREDIT_CORE")
            second = next(row for row in rows if row["source_system"] == "TREASURY")
            first["exposure_eur"] = str(Decimal(first["exposure_eur"]) + Decimal("1.00"))
            second["exposure_eur"] = str(Decimal(second["exposure_eur"]) - Decimal("1.00"))
            _write_rows(path, rows)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(Path(root), offset_source_amounts)
        self.assertEqual(summary["reconciliation"]["variance_eur"], 0.0)
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        failed_sources = {
            item["source_system"]
            for item in summary["reconciliation"]["source_reconciliations"]
            if item["status"] == "FAIL"
        }
        self.assertEqual(failed_sources, {"CREDIT_CORE", "TREASURY"})

    def test_missing_control_file_blocks_publication(self) -> None:
        def remove_control_file(data_dir: Path) -> None:
            (data_dir / "source_control_totals.csv").unlink()

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(Path(root), remove_control_file)
        self.assertEqual(summary["reconciliation"]["control_file_status"], "MISSING")
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")

    def test_wrong_control_header_blocks_with_reason(self) -> None:
        def replace_header(data_dir: Path) -> None:
            path = data_dir / "source_control_totals.csv"
            rows = read_csv(path)
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "source",
                        "record_count",
                        "amount_total_eur",
                        "seed",
                        "exposure_count",
                        "counterparty_count",
                    ],
                )
                writer.writeheader()
                for row in rows:
                    row["source"] = row.pop("source_system")
                    writer.writerow(row)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(Path(root), replace_header)
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertTrue(summary["reconciliation"]["control_errors"])
        self.assertIn("source_system", summary["reconciliation"]["control_errors"][0])

    def test_short_control_row_blocks_with_reason(self) -> None:
        def shorten_control_row(data_dir: Path) -> None:
            path = data_dir / "source_control_totals.csv"
            path.write_text(
                "source_system,record_count,amount_total_eur,seed,exposure_count,counterparty_count\n"
                "CREDIT_CORE,10\n",
                encoding="utf-8",
            )

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(Path(root), shorten_control_row)
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertTrue(summary["reconciliation"]["control_errors"])

    def test_non_numeric_control_amount_blocks_with_reason(self) -> None:
        def corrupt_control_amount(data_dir: Path) -> None:
            path = data_dir / "source_control_totals.csv"
            rows = read_csv(path)
            rows[0]["amount_total_eur"] = "not-a-number"
            _write_rows(path, rows)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(
                Path(root), corrupt_control_amount
            )
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertTrue(
            any("amount_total_eur" in error for error in summary["reconciliation"]["control_errors"])
        )

    def test_nan_control_amount_blocks_with_reason(self) -> None:
        def set_nan_control_amount(data_dir: Path) -> None:
            path = data_dir / "source_control_totals.csv"
            rows = read_csv(path)
            rows[0]["amount_total_eur"] = "NaN"
            _write_rows(path, rows)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(
                Path(root), set_nan_control_amount
            )
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertTrue(
            any("finite" in error for error in summary["reconciliation"]["control_errors"])
        )

    def test_negative_control_record_count_blocks_with_reason(self) -> None:
        def set_negative_record_count(data_dir: Path) -> None:
            path = data_dir / "source_control_totals.csv"
            rows = read_csv(path)
            rows[0]["record_count"] = "-1"
            _write_rows(path, rows)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(
                Path(root), set_negative_record_count
            )
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertTrue(
            any("record_count" in error for error in summary["reconciliation"]["control_errors"])
        )

    def test_duplicate_control_source_blocks_without_double_counting(self) -> None:
        def duplicate_control_row(data_dir: Path) -> None:
            path = data_dir / "source_control_totals.csv"
            rows = read_csv(path)
            rows.append(dict(rows[0]))
            _write_rows(path, rows)

        with tempfile.TemporaryDirectory() as root:
            summary = self.run_pipeline_with_generated_file_mutation(
                Path(root), duplicate_control_row
            )
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")
        self.assertEqual(
            summary["reconciliation"]["control_total_eur"],
            sum(
                item["control_total_eur"]
                for item in summary["reconciliation"]["source_reconciliations"]
                if item["control_total_eur"] is not None
            ),
        )
        self.assertTrue(
            any("duplicate source_system" in error for error in summary["reconciliation"]["control_errors"])
        )

    def test_stale_control_run_identity_blocks_for_seed_or_size_mismatch(self) -> None:
        for identity_field in ("seed", "exposure_count"):
            with self.subTest(identity_field=identity_field), tempfile.TemporaryDirectory() as root:
                def stale_controls(data_dir: Path) -> None:
                    path = data_dir / "source_control_totals.csv"
                    rows = read_csv(path)
                    rows[0][identity_field] = str(int(rows[0][identity_field]) + 1)
                    _write_rows(path, rows)

                summary = self.run_pipeline_with_generated_file_mutation(Path(root), stale_controls)
                self.assertEqual(summary["reconciliation"]["run_identity_status"], "FAIL")
                self.assertEqual(summary["reconciliation"]["status"], "FAIL")
                self.assertEqual(summary["publication_status"], "BLOCKED")

    def test_per_source_tolerance_rounding_boundary(self) -> None:
        for difference, expected_status in (
            (Decimal("0.01"), "PASS"),
            (Decimal("0.02"), "FAIL"),
        ):
            with self.subTest(difference=difference), tempfile.TemporaryDirectory() as root:
                def set_control_difference(data_dir: Path) -> None:
                    path = data_dir / "source_control_totals.csv"
                    rows = read_csv(path)
                    control = next(row for row in rows if row["source_system"] == "CREDIT_CORE")
                    control["amount_total_eur"] = str(
                        Decimal(control["amount_total_eur"]) - difference
                    )
                    _write_rows(path, rows)

                summary = self.run_pipeline_with_generated_file_mutation(
                    Path(root), set_control_difference
                )
                source = next(
                    item
                    for item in summary["reconciliation"]["source_reconciliations"]
                    if item["source_system"] == "CREDIT_CORE"
                )
                self.assertEqual(source["loaded_total_eur"], round(source["loaded_total_eur"], 2))
                self.assertEqual(source["control_total_eur"], round(source["control_total_eur"], 2))
                self.assertEqual(source["amount_variance_eur"], float(difference))
                self.assertEqual(source["status"], expected_status)
                self.assertEqual(summary["reconciliation"]["status"], expected_status)

    def test_default_defects_fail_reconciliation_at_documented_variance(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            summary = run_pipeline(Path(root) / "outputs", 5000, 1000, 239)
        self.assertEqual(summary["reconciliation"]["status"], "FAIL")
        self.assertEqual(summary["reconciliation"]["variance_eur"], -6839792.0)
        self.assertEqual(summary["publication_status"], "BLOCKED")

    def test_clean_generation_has_no_quality_issues(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            _, exposure_file = generate_portfolio(Path(root), 200, 40, 42, inject_defects=False)
            issues, summary = evaluate_rows(read_csv(exposure_file), date(2026, 9, 30))
            self.assertEqual(issues, [])
            self.assertEqual(summary["gate"], "PASS")

    def test_invalid_generation_size_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                generate_portfolio(Path(root), 10, 11)

    def test_control_matrix_and_lineage_are_reviewable(self) -> None:
        root = Path(__file__).resolve().parents[1]
        with (root / "governance" / "bcbs239_control_matrix.csv").open(newline="", encoding="utf-8") as handle:
            controls = list(csv.DictReader(handle))
        with (root / "docs" / "lineage" / "field_mappings.csv").open(newline="", encoding="utf-8") as handle:
            mappings = list(csv.DictReader(handle))
        self.assertEqual(len(controls), 14)
        self.assertEqual(len({row["principle"] for row in controls}), 14)
        self.assertGreaterEqual(len(mappings), 20)

    def test_public_csv_ingestion_records_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            source = root_path / "eba.csv"
            source.write_text("country,capital_ratio\nIE,16.2\n", encoding="utf-8")
            manifest_path = ingest_public_csv(
                source,
                root_path / "data",
                "EBA Transparency",
                "https://www.eba.europa.eu/risk-analysis-and-data/eu-wide-transparency-exercise",
                "2026",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["row_count_excluding_header"], 1)
            self.assertEqual(manifest["columns"], ["country", "capital_ratio"])
            self.assertEqual(len(manifest["sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
