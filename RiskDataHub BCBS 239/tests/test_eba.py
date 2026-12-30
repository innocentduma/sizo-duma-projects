"""Tests for the EBA enrichment, using fixtures with the real EBA schema."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from riskdatahub.eba import own_funds_by_nsa, run_eba_enrichment, sovereign_by_nsa

OTH_COLUMNS = ["LEI_Code", "NSA", "Period", "Item", "Label", "ASSETS_FV",
               "ASSETS_Stages", "Exposure", "Financial_instruments", "Amount",
               "Fin_end_year", "n_quarters", "Row", "Column", "Sheet"]
SOV_COLUMNS = ["LEI_Code", "NSA", "Period", "Item", "Label", "Country",
               "Accounting_portfolio", "Maturity", "Amount", "Row", "Column", "Sheet"]
CRE_COLUMNS = ["LEI_Code", "NSA", "Period", "Item", "Label", "Portfolio", "Country",
               "Country_rank", "Exposure", "Status", "Perf_Status", "NACE_codes",
               "Amount", "Row", "Column", "Sheet"]

def write(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "0") for c in columns})

def oth_row(lei: str, nsa: str, amount: float, period: str = "202506") -> dict:
    return {"LEI_Code": lei, "NSA": nsa, "Period": period, "Item": "2520101",
            "Label": "OWN FUNDS", "Amount": amount, "Sheet": "Capital"}

def sov_row(lei: str, nsa: str, country: str, maturity: str, amount: float) -> dict:
    return {"LEI_Code": lei, "NSA": nsa, "Period": "202506", "Item": "2520810",
            "Label": "Direct exposures", "Country": country, "Maturity": maturity,
            "Amount": amount, "Sheet": "Sovereign"}

class EbaEnrichmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.public = Path(self.tmp.name) / "public"
        self.public.mkdir()
        write(self.public / "tr_oth.csv", OTH_COLUMNS, [
            oth_row("LEI1", "IE", 100.0),
            oth_row("LEI2", "IE", 50.0),
            oth_row("LEI3", "DE", 200.0),
            oth_row("LEI1", "IE", 999.0, period="202412"),
        ])
        write(self.public / "tr_sov.csv", SOV_COLUMNS, [
            sov_row("LEI1", "IE", "10", "1", 30.0),
            sov_row("LEI1", "IE", "10", "2", 70.0),
            sov_row("LEI1", "IE", "10", "8", 100.0),
            sov_row("LEI1", "IE", "9", "1", 20.0),
            sov_row("LEI1", "IE", "9", "8", 20.0),
            sov_row("LEI3", "DE", "10", "1", 400.0),
            sov_row("LEI3", "DE", "10", "8", 400.0),
        ])
        write(self.public / "tr_cre.csv", CRE_COLUMNS, [
            {"LEI_Code": "LEI1", "NSA": "IE", "Period": "202506", "Item": "2520522",
             "Label": "Exposure value", "Amount": 1.0, "Sheet": "Credit Risk_STA_a"},
        ])

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_own_funds_aggregates_by_nsa_for_locked_period(self) -> None:
        table, control = own_funds_by_nsa(self.public, "202506")
        self.assertEqual(
            table,
            [{"nsa": "DE", "bank_count": 1, "own_funds_amount_as_reported": 200.0},
             {"nsa": "IE", "bank_count": 2, "own_funds_amount_as_reported": 150.0}],
        )
        self.assertEqual(control["bank_count"], 3)
        self.assertEqual(control["variance_amount_as_reported"], 0.0)
        self.assertEqual(control["status"], "PASS")

    def test_sovereign_uses_maturity_total_only(self) -> None:
        table, control = sovereign_by_nsa(self.public, "202506")
        self.assertEqual(
            table,
            [{"nsa": "DE", "bank_count": 1,
             "sovereign_direct_exposure_amount_as_reported": 400.0},
             {"nsa": "IE", "bank_count": 1,
             "sovereign_direct_exposure_amount_as_reported": 120.0}],
        )
        self.assertEqual(control["maturity_reconciliation_breaks"], [])
        self.assertEqual(control["status"], "PASS")

    def test_maturity_break_blocks_publication(self) -> None:
        write(self.public / "tr_sov.csv", SOV_COLUMNS, [
            sov_row("LEI1", "IE", "10", "1", 30.0),
            sov_row("LEI1", "IE", "10", "8", 100.0),
        ])
        summary = run_eba_enrichment(
            self.public,
            Path(self.tmp.name) / "derived",
            Path(self.tmp.name) / "public_manifest.json",
            "202506",
        )
        self.assertEqual(summary["publication_status"], "BLOCKED")
        sov_control = summary["reconciliation"][1]
        self.assertEqual(sov_control["status"], "FAIL")
        self.assertEqual(len(sov_control["maturity_reconciliation_breaks"]), 1)

    def test_missing_source_file_fails_clearly(self) -> None:
        (self.public / "tr_sov.csv").unlink()
        with self.assertRaises(FileNotFoundError):
            run_eba_enrichment(
                self.public,
                Path(self.tmp.name) / "derived",
                Path(self.tmp.name) / "public_manifest.json",
                "202506",
            )

    def test_manifest_not_rewritten_when_inputs_unchanged(self) -> None:
        manifest_path = Path(self.tmp.name) / "public_manifest.json"
        derived = Path(self.tmp.name) / "derived"
        run_eba_enrichment(self.public, derived, manifest_path, "202506")
        first = manifest_path.read_bytes()
        run_eba_enrichment(self.public, derived, manifest_path, "202506")
        self.assertEqual(manifest_path.read_bytes(), first)
        write(self.public / "tr_cre.csv", CRE_COLUMNS, [
            {"LEI_Code": "LEI1", "NSA": "IE", "Period": "202506", "Item": "2520522",
             "Label": "Exposure value", "Amount": 2.0, "Sheet": "Credit Risk_STA_a"},
        ])
        run_eba_enrichment(self.public, derived, manifest_path, "202506")
        self.assertNotEqual(manifest_path.read_bytes(), first)

    def test_fetch_eba_verifies_hash_and_skips_existing(self) -> None:
        import hashlib
        import io
        import json as json_module

        from riskdatahub.eba import fetch_eba_files

        payloads = {name: f"fake-{name}".encode() for name in
                    ("tr_cre.csv", "tr_sov.csv", "tr_oth.csv")}
        manifest_path = Path(self.tmp.name) / "public_manifest.json"
        manifest_path.write_text(json_module.dumps({"files": [
            {"file_name": name, "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in payloads.items()
        ]}), encoding="utf-8")
        public = Path(self.tmp.name) / "fetch_public"
        calls = []

        def opener(request):
            name = request.full_url.rsplit("/", 1)[-1]
            calls.append(name)
            return io.BytesIO(payloads[name])

        results = fetch_eba_files(public, manifest_path, opener=opener)
        self.assertEqual([r["status"] for r in results], ["downloaded_verified"] * 3)
        self.assertEqual(sorted(calls), sorted(payloads))
        for name, data in payloads.items():
            self.assertEqual((public / name).read_bytes(), data)
        results = fetch_eba_files(public, manifest_path, opener=opener)
        self.assertEqual([r["status"] for r in results], ["skipped_verified"] * 3)
        self.assertEqual(len(calls), 3)

        def bad_opener(request):
            return io.BytesIO(b"corrupted")

        (public / "tr_cre.csv").unlink()
        with self.assertRaises(ValueError):
            fetch_eba_files(public, manifest_path, opener=bad_opener)
        self.assertFalse((public / "tr_cre.csv").exists())
        self.assertFalse((public / "tr_cre.csv.part").exists())

if __name__ == "__main__":
    unittest.main()
