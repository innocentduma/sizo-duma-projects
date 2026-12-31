import sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dashboards"), str(ROOT / "src")]
try:
    import app
except ImportError:
    app = None
from riskdatahub.pipeline import run_pipeline

@unittest.skipUnless(app, "dashboard dependencies not installed")
class DashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); out = Path(cls.tmp.name) / "outputs"
        run_pipeline(out, 5000, 1000, 239, True); cls.bad = app.load(ROOT, out)
        run_pipeline(out, 5000, 1000, 239, False, ledger_break=True); cls.broken = app.load(ROOT, out)
        run_pipeline(out, 5000, 1000, 239, False); cls.d = app.load(ROOT, out)
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def test_synthetic_locked_figures(self):
        s = self.d["run_summary"]
        self.assertEqual((s["gross_exposure_eur"], s["lineage_coverage_pct"], self.d["reconciliation"]["variance_eur"]), (12541876992.0, 100.0, 0.0))
        self.assertEqual(self.broken["reconciliation"]["variance_eur"], -100000.0)
        self.assertEqual(self.bad["reconciliation"]["variance_eur"], -6839792.0)
    def test_eba_locked_totals(self):
        self.assertAlmostEqual(self.d["own_funds_by_nsa_202506"].own_funds_eur_million.sum(), 2057348.18, 1)
        self.assertAlmostEqual(self.d["sovereign_by_nsa_202506"].sovereign_direct_exposure_eur_million.sum(), 4014760.6529, 2)
    def test_status_table(self):
        got = dict(zip([p.split()[0] for p in self.d["principles"].principle], self.d["principles"].status))
        want = {str(i): "Proved" if i in (3, 4) else "Not proved" if i in (10, 11) else "Not applicable" if i > 11 else "Partly proved" for i in range(1, 15)}
        self.assertEqual(got, want)
    def test_pages_and_filters(self):
        for d in (self.d, self.bad):
            for name in app.PAGES: app.page(name, d)
        level = self.bad["quality_issues"].severity.iloc[0]
        self.assertEqual({r["severity"] for r in app.issues(self.bad, [level])}, {level})
        rule = self.bad["quality_issues"].rule_id.iloc[0]
        self.assertEqual({r["rule_id"] for r in app.issues(self.bad, None, {"points": [{"x": rule}]})}, {rule})
        self.assertEqual(list(app.subset(self.d["sector_exposure"], "sector", ["Public Sector"]).sector), ["Public Sector"])
        app.nsa(self.d, ["AT"])
    def test_concentration_and_locked_counts(self):
        c = app.concentration(self.d)
        self.assertTrue(0 < c[1] <= c[5] <= c[10] <= 1)
        for key in ("sector", "country"):
            self.assertAlmostEqual(self.d[key + "_exposure"].exposure_eur.sum(), self.d["run_summary"]["gross_exposure_eur"], 1)
        checks = self.d["eba_202506_summary"]["reconciliation"]
        self.assertEqual({x["status"] for x in checks}, {"PASS"})
        self.assertEqual({x["control_id"]: float(x["variance_eur_million"]) for x in checks},
                         {"REC-EBA-OWN-001": 0.0, "REC-EBA-SOV-001": 0.0, "REC-EBA-CRE-001": -0.0001})
        app.credit_view(self.d, ["AT"])
        self.assertIn(119, [int(x["named_bank_count"]) for x in checks])

    def test_counterparty_filters(self):
        cp = self.d["counterparty_exposure"]; first = cp.counterparty_id.iloc[0]; top = float(cp.exposure_eur.max())
        self.assertEqual([r["counterparty_id"] for r in app.counterparties(self.d, click={"points": [{"y": first}]})], [first])
        self.assertEqual(len(app.counterparties(self.d, [top, top])), int((cp.exposure_eur == top).sum()))
        self.assertEqual(app.counterparties(self.d, [-2, -1]), [])

    def test_scope_panel(self):
        text = " ".join(app.scope_points(self.d))
        for expected in ("202506", "EUR million", "119 named banks plus one", "All Other banks", "25 countries plus OT",
                         "2520101", "2057348.18", "2520810", "4014760.6529", "maturity 8", "not national"):
            self.assertIn(expected, text)
        self.assertIn("Scope and method", str(app.page("EBA real data", self.d)))

    def test_missing_file_message(self):
        with self.assertRaisesRegex(FileNotFoundError, "riskdatahub.cli run"):
            app.load(ROOT, Path(self.tmp.name) / "none")
