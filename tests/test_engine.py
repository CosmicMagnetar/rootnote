import unittest
from engine import *

class EngineTests(unittest.TestCase):
    def test_failure_reproduced(self):
        s=record(DEFAULT_FLAGS)
        r=investigate(s)
        self.assertTrue(r['reproduced'])
        self.assertFalse(r['observed']['ok'])
    def test_minimal_cause(self):
        r=investigate(record(DEFAULT_FLAGS))
        self.assertEqual(r['minimal_failure_sets'],[['checkout_v2','payment_route','fraud_guard']])
    def test_repair_all_three(self):
        r=investigate(record(DEFAULT_FLAGS))
        fixes={x['change']:x['resolved'] for x in r['repair_candidates']}
        self.assertTrue(all(fixes[x] for x in ('checkout_v2','payment_route','fraud_guard')))
        self.assertFalse(fixes['retry_enabled'])
    def test_healthy(self):
        r=investigate(record(BASELINE))
        self.assertTrue(r['observed']['ok'])
        self.assertEqual(r['minimal_failure_sets'],[])
    def test_bool_is_not_int(self):
        x=dict(DEFAULT_FLAGS);x['checkout_v2']=1
        with self.assertRaises(ValueError): validate_flags(x)
    def test_missing_flag_fails(self):
        with self.assertRaises(ValueError):validate_flags({})
    def test_exhaustive_trial_count(self):
        r=investigate(record(DEFAULT_FLAGS))
        self.assertEqual(len(r['trials']),16)

if __name__=='__main__':unittest.main()
