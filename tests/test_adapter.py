import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from adapter import analyze_scenario,generate_regression,read_scenario,AdapterError
ROOT=Path(__file__).resolve().parents[1]
SCENARIO=ROOT/'adapters'/'checkout.json'
class TestAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.report=analyze_scenario(SCENARIO)
    def test_external_process_executed(self):self.assertEqual(self.report['status'],'verified_in_test_space')
    def test_full_matrix(self):self.assertEqual(len(self.report['trials']),16)
    def test_three_flag_signature(self):
        self.assertEqual(self.report['minimal_failure_signatures'],[['checkout_v2','payment_route','fraud_guard']])
    def test_retry_irrelevant(self):self.assertFalse(any('retry_enabled' in s for s in self.report['minimal_failure_signatures']))
    def test_verified_repairs(self):self.assertEqual(len(self.report['minimum_repairs']),3)
    def test_minimality_witnesses(self):self.assertTrue(all(w['minimality_checked'] for w in self.report['minimality_witnesses']))
    def test_valid_receipt_hash(self):self.assertEqual(len(self.report['receipt_sha256']),64)
    def test_generated_test_runs(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test_generated.py'
            path.write_text(generate_regression(SCENARIO,self.report))
            p=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(Path(d)),'-p','test_generated.py','-v'],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
    def test_no_shell_commands(self):
        data=read_scenario(SCENARIO)
        self.assertIsInstance(data['command'],list)
    def test_reject_nonmatching_keys(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'s.json';p.write_text(json.dumps({**read_scenario(SCENARIO),'failing':{'unknown':1}}))
            with self.assertRaises(AdapterError):read_scenario(p)

    def test_another_failure_is_neither_reproduction_nor_repair(self):
        from unittest.mock import patch

        def run(_scenario, flags, *, cwd):
            if flags["checkout_v2"] and flags["payment_route"] == "beta":
                code = "ORIGINAL"
            elif flags["checkout_v2"]:
                code = "DIFFERENT"
            else:
                code = "PASS"
            return {"ok": code == "PASS", "code": code, "valid": True}

        with patch("adapter.run_case", side_effect=run):
            report = analyze_scenario(SCENARIO)
        self.assertEqual(report["status"], "verified_in_test_space")
        self.assertEqual(report["minimal_failure_signatures"], [["checkout_v2", "payment_route"]])
        self.assertTrue(any(t["failed"] and not t["reproduces_incident"] for t in report["trials"]))
        self.assertEqual([r["changes"][0]["flag"] for r in report["minimum_repairs"]], ["checkout_v2"])

    def test_endpoint_drift_between_repeat_batches_is_inconclusive(self):
        from unittest.mock import patch

        count = 0

        def run(_scenario, flags, *, cwd):
            nonlocal count
            count += 1
            if not flags["checkout_v2"]:
                code = "PASS"
            else:
                code = "ORIGINAL" if count <= 6 else "DRIFT"
            return {"ok": code == "PASS", "code": code, "valid": True}

        with patch("adapter.run_case", side_effect=run):
            report = analyze_scenario(SCENARIO)
        self.assertEqual(report["status"], "inconclusive")
        self.assertEqual(report["minimum_repairs"], [])
