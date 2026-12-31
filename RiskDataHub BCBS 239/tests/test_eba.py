"""Tests for the EBA enrichment, using fixtures with the real EBA schema."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook

from riskdatahub.eba import (
    DOCUMENTATION_FILES,
    credit_by_nsa,
    fetch_eba_files,
    load_country_metadata,
    own_funds_by_nsa,
    run_eba_enrichment,
    sovereign_by_nsa,
)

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


def write_country_metadata(path: Path, rows: list[tuple[object, str, str]]) -> None:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Country"
    worksheet.append(["Country", "Label", "ISO_code"])
    for row in rows:
        worksheet.append(row)
    workbook.save(path)
    workbook.close()


def oth_row(lei: str, nsa: str, amount: float, period: str = "202506") -> dict:
    return {"LEI_Code": lei, "NSA": nsa, "Period": period, "Item": "2520101",
            "Label": "OWN FUNDS", "Amount": amount, "Sheet": "Capital"}

def sov_row(lei: str, nsa: str, country: str, maturity: str, amount: float) -> dict:
    return {"LEI_Code": lei, "NSA": nsa, "Period": "202506", "Item": "2520810",
            "Label": "Direct exposures", "Country": country, "Maturity": maturity,
            "Amount": amount, "Sheet": "Sovereign"}

def cre_row(lei, nsa, item, portfolio, amount):
    sheets = {'1': 'Credit Risk_STA_a', '2': 'Credit Risk_IRB_a'}
    return {'LEI_Code': lei, 'NSA': nsa, 'Period': '202506', 'Item': item, 'Label': 'Credit', 'Portfolio': portfolio, 'Amount': amount, 'Sheet': sheets[portfolio]}

def cre_rows(lei, nsa, original, value, sta, irb):
    return [cre_row(lei, nsa, '2520501', '1', original), cre_row(lei, nsa, '2520521', '1', value), cre_row(lei, nsa, '2520531', '1', sta), cre_row(lei, nsa, '2520531', '2', irb)]

class EbaEnrichmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.public = Path(self.tmp.name) / "public"
        self.public.mkdir()
        write_country_metadata(
            self.public / "TR_Metadata.xlsx",
            [(0, "Total / No breakdown", "00"), (10, "Germany", "DE"), (9, "Ireland", "IE")],
        )
        fixture_metadata = dict(DOCUMENTATION_FILES)
        fixture_metadata["TR_Metadata.xlsx"] = {
            "byte_size": (self.public / "TR_Metadata.xlsx").stat().st_size,
            "sha256": hashlib.sha256(
                (self.public / "TR_Metadata.xlsx").read_bytes()
            ).hexdigest(),
        }
        self.documentation_patcher = patch(
            "riskdatahub.eba.DOCUMENTATION_FILES", fixture_metadata
        )
        self.documentation_patcher.start()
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
            *cre_rows("LEI1", "IE", 1000.0, 900.0, 300.0, 200.0),
            *cre_rows("LEI2", "IE", 500.0, 450.0, 100.0, 50.0),
            *cre_rows("LEI3", "DE", 2000.0, 1800.0, 700.0, 600.0),
            {"LEI_Code": "LEI1", "NSA": "IE", "Period": "202506", "Item": "2520522",
             "Label": "Exposure value", "Amount": 1.0, "Sheet": "Credit Risk_STA_a"},
        ])

    def test_credit_aggregates_by_nsa_with_sta_irb_split(self) -> None:
        table, control = credit_by_nsa(self.public, '202506')
        by_nsa = {r['nsa']: r for r in table}
        self.assertEqual(by_nsa['IE']['original_exposure_eur_million'], 1500.0)
        self.assertEqual(by_nsa['IE']['exposure_value_eur_million'], 1350.0)
        self.assertEqual(by_nsa['IE']['risk_exposure_amount_sta_eur_million'], 400.0)
        self.assertEqual(by_nsa['IE']['risk_exposure_amount_irb_eur_million'], 250.0)
        self.assertEqual(by_nsa['IE']['risk_exposure_amount_eur_million'], 650.0)
        self.assertEqual(by_nsa['DE']['risk_exposure_amount_eur_million'], 1300.0)
        self.assertEqual(control['control_id'], 'REC-EBA-CRE-001')
        self.assertEqual(control['status'], 'PASS')
        self.assertEqual(control['named_bank_count'], 3)
        self.assertEqual(control['measures']['original_exposure_eur_million']['source_total_eur_million'], 3500.0)

    def test_credit_missing_measure_raises(self) -> None:
        write(self.public / 'tr_cre.csv', CRE_COLUMNS, cre_rows('LEI1', 'IE', 1.0, 1.0, 1.0, 1.0)[:3])
        with self.assertRaisesRegex(ValueError, 'Missing credit measures'):
            credit_by_nsa(self.public, '202506')

    def test_credit_duplicate_row_raises(self) -> None:
        rows = cre_rows('LEI1', 'IE', 1.0, 1.0, 1.0, 1.0)
        write(self.public / 'tr_cre.csv', CRE_COLUMNS, rows + rows[:1])
        with self.assertRaisesRegex(ValueError, 'Duplicate credit row'):
            credit_by_nsa(self.public, '202506')
    def tearDown(self) -> None:
        self.documentation_patcher.stop()
        self.tmp.cleanup()

    def test_own_funds_aggregates_by_nsa_for_locked_period(self) -> None:
        table, control = own_funds_by_nsa(self.public, "202506")
        self.assertEqual(
            table,
            [
                {
                    "nsa": "DE",
                    "nsa_label": "DE",
                    "named_bank_count": 1,
                    "aggregate_row_count": 0,
                    "own_funds_eur_million": 200.0,
                },
                {
                    "nsa": "IE",
                    "nsa_label": "IE",
                    "named_bank_count": 2,
                    "aggregate_row_count": 0,
                    "own_funds_eur_million": 150.0,
                },
            ],
        )
        self.assertEqual(control["named_bank_count"], 3)
        self.assertEqual(control["aggregate_row_count"], 0)
        self.assertEqual(control["variance_eur_million"], 0.0)
        self.assertEqual(control["status"], "PASS")

    def test_sovereign_uses_maturity_total_only(self) -> None:
        table, control = sovereign_by_nsa(
            self.public, "202506", load_country_metadata(self.public / "TR_Metadata.xlsx")
        )
        self.assertEqual(
            table,
            [
                {
                    "nsa": "DE",
                    "nsa_label": "DE",
                    "named_bank_count": 1,
                    "aggregate_row_count": 0,
                    "sovereign_direct_exposure_eur_million": 400.0,
                    "country_codes_decoded": "10=Germany (DE)",
                },
                {
                    "nsa": "IE",
                    "nsa_label": "IE",
                    "named_bank_count": 1,
                    "aggregate_row_count": 0,
                    "sovereign_direct_exposure_eur_million": 120.0,
                    "country_codes_decoded": "10=Germany (DE); 9=Ireland (IE)",
                },
            ],
        )
        self.assertEqual(control["maturity_reconciliation_breaks"], [])
        self.assertEqual(control["country_code_decoding"]["decoded_count"], 2)
        self.assertEqual(control["country_code_decoding"]["undecoded_count"], 0)
        self.assertEqual(control["named_bank_count"], 2)
        self.assertEqual(control["status"], "PASS")

    def test_aggregate_row_is_counted_separately_from_named_banks(self) -> None:
        rows = [oth_row(f"LEI{index}", "IE", 1.0) for index in range(119)]
        rows.append(oth_row("XXXXXXXXXXXXXXXXXXXX", "OT", 50795.8383758873))
        write(self.public / "tr_oth.csv", OTH_COLUMNS, rows)

        table, control = own_funds_by_nsa(self.public, "202506")

        self.assertEqual(control["named_bank_count"], 119)
        self.assertEqual(control["aggregate_row_count"], 1)
        self.assertEqual(control["aggregate_label"], "All Other banks")
        self.assertEqual(control["country_count"], 1)
        self.assertEqual(control["aggregate_nsa_count"], 1)
        aggregate = next(row for row in table if row["nsa"] == "OT")
        self.assertEqual(aggregate["nsa_label"], "OT (All Other banks)")
        self.assertEqual(aggregate["named_bank_count"], 0)
        self.assertEqual(aggregate["aggregate_row_count"], 1)
        self.assertEqual(aggregate["own_funds_eur_million"], 50795.8384)

    def test_eur_million_unit_and_output_field_names(self) -> None:
        summary = run_eba_enrichment(
            self.public,
            Path(self.tmp.name) / "derived",
            Path(self.tmp.name) / "public_manifest.json",
            "202506",
        )
        self.assertEqual(summary["amount_unit"], "EUR million")
        self.assertAlmostEqual(
            summary["evidence"]["tr_oth_csv_amount_eur_million"], 10132.42478735
        )
        with (Path(self.tmp.name) / "derived" / "own_funds_by_nsa_202506.csv").open(
            newline="", encoding="utf-8"
        ) as handle:
            own_headers = next(csv.reader(handle))
        with (Path(self.tmp.name) / "derived" / "sovereign_by_nsa_202506.csv").open(
            newline="", encoding="utf-8"
        ) as handle:
            sovereign_headers = next(csv.reader(handle))
        self.assertIn("own_funds_eur_million", own_headers)
        self.assertIn("sovereign_direct_exposure_eur_million", sovereign_headers)
        self.assertTrue(
            all(
                key.endswith("_eur_million")
                for control in summary["reconciliation"]
                for key in control
                if key.startswith(("source_total_", "report_total_", "variance_"))
            )
        )

    def test_undecoded_country_code_blocks_publication(self) -> None:
        write(self.public / "tr_sov.csv", SOV_COLUMNS, [
            sov_row("LEI1", "IE", "999", "1", 30.0),
            sov_row("LEI1", "IE", "999", "8", 30.0),
        ])
        summary = run_eba_enrichment(
            self.public,
            Path(self.tmp.name) / "derived",
            Path(self.tmp.name) / "public_manifest.json",
            "202506",
        )
        control = summary["reconciliation"][1]
        self.assertEqual(control["country_code_decoding"]["undecoded_count"], 1)
        self.assertEqual(control["country_code_decoding"]["undecoded"], ["999"])
        self.assertEqual(control["status"], "FAIL")
        self.assertEqual(summary["publication_status"], "BLOCKED")

    def test_missing_country_metadata_blocks_with_fetch_instruction(self) -> None:
        metadata_path = self.public / "TR_Metadata.xlsx"
        metadata_path.unlink()
        with self.assertRaisesRegex(FileNotFoundError, "fetch-eba"):
            run_eba_enrichment(
                self.public,
                Path(self.tmp.name) / "derived",
                Path(self.tmp.name) / "public_manifest.json",
                "202506",
            )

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
            *cre_rows("LEI1", "IE", 1000.0, 900.0, 300.0, 200.0),
            *cre_rows("LEI2", "IE", 500.0, 450.0, 100.0, 50.0),
            *cre_rows("LEI3", "DE", 2000.0, 1800.0, 700.0, 600.0),
            {"LEI_Code": "LEI1", "NSA": "IE", "Period": "202506", "Item": "2520522",
             "Label": "Exposure value", "Amount": 2.0, "Sheet": "Credit Risk_STA_a"},
        ])
        run_eba_enrichment(self.public, derived, manifest_path, "202506")
        self.assertNotEqual(manifest_path.read_bytes(), first)

    def test_fetch_eba_verifies_hash_and_skips_existing(self) -> None:
        from riskdatahub.eba import EBA_FILES

        self.assertEqual(
            DOCUMENTATION_FILES,
            {
                "TR_Metadata.xlsx": {
                    "byte_size": 2782361,
                    "sha256": "8110aea2ed614bc86cb5e00058787e8fe2b5e1ce816a5ec1f9346647668eb5df",
                },
                "SDD.xlsx": {
                    "byte_size": 58751,
                    "sha256": "8b7fdf40bacb79d0bd51564c4cc157f68261a2290a209db18df9fa8eb6ee66cb",
                },
                "CSV_and_Tools_guide_Transparency_2025.pdf": {
                    "byte_size": 1110181,
                    "sha256": "bee4de9c8621b941d2ea48d921ae2f0c18c2e3806798cb26aa5218d8c498393d",
                },
            },
        )
        payloads = {
            name: f"fixture-{name}".encode()
            for name in (*EBA_FILES, *DOCUMENTATION_FILES)
        }
        documentation_files = {
            name: {
                "byte_size": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
            for name, payload in payloads.items()
            if name not in EBA_FILES
        }
        manifest_path = Path(self.tmp.name) / "public_manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "files": [
                        {"file_name": name, "sha256": hashlib.sha256(payloads[name]).hexdigest()}
                        for name in EBA_FILES
                    ]
                }
            ),
            encoding="utf-8",
        )
        public = Path(self.tmp.name) / "fetch_public"
        calls = []

        def opener(request):
            name = request.full_url.rsplit("/", 1)[-1]
            calls.append(name)
            return io.BytesIO(payloads[name])

        with patch("riskdatahub.eba.DOCUMENTATION_FILES", documentation_files):
            results = fetch_eba_files(public, manifest_path, opener=opener)
            self.assertEqual([r["status"] for r in results], ["downloaded_verified"] * 6)
            self.assertEqual(sorted(calls), sorted(payloads))
            for name, data in payloads.items():
                self.assertEqual((public / name).read_bytes(), data)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_entries = {entry["file_name"]: entry for entry in manifest["files"]}
            self.assertEqual(set(manifest_entries), set(payloads))
            for name in documentation_files:
                self.assertTrue(manifest_entries[name]["documentation"])
                self.assertEqual(
                    manifest_entries[name]["sha256"], documentation_files[name]["sha256"]
                )
            results = fetch_eba_files(public, manifest_path, opener=opener)
            self.assertEqual([r["status"] for r in results], ["skipped_verified"] * 6)
            self.assertEqual(len(calls), 6)

        def bad_opener(request):
            return io.BytesIO(b"corrupted")

        (public / "tr_cre.csv").unlink()
        with patch("riskdatahub.eba.DOCUMENTATION_FILES", documentation_files):
            with self.assertRaises(ValueError):
                fetch_eba_files(public, manifest_path, opener=bad_opener)
        self.assertFalse((public / "tr_cre.csv").exists())
        self.assertFalse((public / "tr_cre.csv.part").exists())

    def test_documentation_hash_mismatch_blocks_download(self) -> None:
        payloads = {
            "tr_cre.csv": b"fixture-tr_cre.csv",
            "tr_sov.csv": b"fixture-tr_sov.csv",
            "tr_oth.csv": b"fixture-tr_oth.csv",
            "TR_Metadata.xlsx": b"not-the-metadata",
            "SDD.xlsx": b"fixture-sdd",
            "CSV_and_Tools_guide_Transparency_2025.pdf": b"fixture-guide",
        }
        documentation_files = {
            name: {"byte_size": 1, "sha256": "0" * 64}
            for name in DOCUMENTATION_FILES
        }
        manifest_path = Path(self.tmp.name) / "manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "files": [
                        {
                            "file_name": name,
                            "sha256": hashlib.sha256(payloads[name]).hexdigest(),
                        }
                        for name in ("tr_cre.csv", "tr_sov.csv", "tr_oth.csv")
                    ]
                }
            ),
            encoding="utf-8",
        )

        def opener(request):
            return io.BytesIO(payloads[request.full_url.rsplit("/", 1)[-1]])

        with patch("riskdatahub.eba.DOCUMENTATION_FILES", documentation_files):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch for EBA documentation"):
                fetch_eba_files(
                    Path(self.tmp.name) / "public",
                    manifest_path,
                    opener=opener,
                )

if __name__ == "__main__":
    unittest.main()
