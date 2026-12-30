from __future__ import annotations

import tempfile
import unittest
import csv
import json
from datetime import date
from pathlib import Path

from riskdatahub.generator import generate_portfolio
from riskdatahub.pipeline import read_csv, run_pipeline
from riskdatahub.public_sources import ingest_public_csv
from riskdatahub.quality import evaluate_rows


class RiskDataHubTests(unittest.TestCase):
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
            self.assertEqual(summary["reconciliation"]["status"], "PASS")
            self.assertEqual(summary["reconciliation"]["records_in"], 500)
            self.assertTrue((root_path / "outputs" / "run_summary.json").exists())
            self.assertTrue((root_path / "outputs" / "quality_issues.csv").exists())
            self.assertTrue((root_path / "outputs" / "remediation_register.csv").exists())
            self.assertTrue((root_path / "outputs" / "source_to_report_certificate.json").exists())
            self.assertEqual(summary["publication_status"], "BLOCKED")
            self.assertEqual(summary["lineage_coverage_pct"], 100)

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
