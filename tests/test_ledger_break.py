"""The ledger control total is independent of report rows and gates publication."""

import tempfile
import unittest
from pathlib import Path

from riskdatahub.pipeline import run_pipeline

class LedgerBreakTest(unittest.TestCase):
    def test_ledger_break_blocks_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            clean = run_pipeline(Path(tmp) / "clean" / "outputs", 500, 50, 239, False)
            broken = run_pipeline(
                Path(tmp) / "broken" / "outputs", 500, 50, 239, False, ledger_break=True
            )
        self.assertEqual(clean["reconciliation"]["status"], "PASS")
        self.assertEqual(clean["publication_status"], "READY")
        self.assertEqual(broken["reconciliation"]["status"], "FAIL")
        self.assertEqual(broken["publication_status"], "BLOCKED")
        self.assertAlmostEqual(broken["reconciliation"]["variance_eur"], -100_000.0, delta=1.0)
        self.assertEqual(
            clean["reconciliation"]["source_total_eur"],
            broken["reconciliation"]["source_total_eur"],
        )
        self.assertNotEqual(
            clean["reconciliation"]["control_total_eur"],
            broken["reconciliation"]["control_total_eur"],
        )

if __name__ == "__main__":
    unittest.main()
