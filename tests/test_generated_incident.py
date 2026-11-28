# Generated Rootnote regression evidence for external acceptance-test adapter.
import unittest
from adapter import read_scenario, run_case
from pathlib import Path
SCENARIO = Path(__file__).resolve().parent / '../adapters/checkout.json'
ROOT = SCENARIO.parent.parent if SCENARIO.parent.name == "adapters" else SCENARIO.parent
FAILING = {'checkout_v2': True, 'payment_route': 'beta', 'fraud_guard': False, 'retry_enabled': True}
INCIDENT_CODE = 'CHECKOUT-502'
HEALTHY = {'checkout_v2': False, 'payment_route': 'stable', 'fraud_guard': True, 'retry_enabled': False}
REPAIRS = [{'checkout_v2': False, 'payment_route': 'beta', 'fraud_guard': False, 'retry_enabled': True}, {'checkout_v2': True, 'payment_route': 'stable', 'fraud_guard': False, 'retry_enabled': True}, {'checkout_v2': True, 'payment_route': 'beta', 'fraud_guard': True, 'retry_enabled': True}]
class RootnoteIncidentRegression(unittest.TestCase):
    def test_original_failure_is_reproducible(self):
        r=run_case(read_scenario(SCENARIO),FAILING,cwd=ROOT)
        self.assertTrue(r["valid"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], INCIDENT_CODE)
    def test_healthy_reference_passes(self):
        r=run_case(read_scenario(SCENARIO),HEALTHY,cwd=ROOT)
        self.assertTrue(r["valid"] and r["ok"])
    def test_verified_repairs_pass(self):
        for f in REPAIRS:
            with self.subTest(f=f):
                r=run_case(read_scenario(SCENARIO),f,cwd=ROOT)
                self.assertTrue(r["valid"] and r["ok"])
