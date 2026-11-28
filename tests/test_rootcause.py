import unittest
from engine import BASELINE, DEFAULT_FLAGS, record, compare_states, verify_repairs, create_regression_test, complete_investigation

class RootCauseTests(unittest.TestCase):
    def test_diff_marks_four_changes(self):
        x=compare_states(BASELINE,DEFAULT_FLAGS)
        self.assertEqual(x['changed_count'],4)
        self.assertTrue(x['outcome_changed'])
    def test_exact_single_repair_paths(self):
        x=verify_repairs(record(DEFAULT_FLAGS))
        self.assertEqual(x['status'],'repairs_verified_in_sample')
        self.assertEqual({v['changes'][0]['flag'] for v in x['minimum_repairs']},{'checkout_v2','payment_route','fraud_guard'})
        self.assertNotIn('retry_enabled',{v['changes'][0]['flag'] for v in x['minimum_repairs']})
    def test_good_capture_has_no_fixes(self):
        x=verify_repairs(record(BASELINE))
        self.assertEqual(x['status'],'not_failing')
        self.assertEqual(x['minimum_repairs'],[])
    def test_generated_regression_compiles(self):
        source=create_regression_test(record(DEFAULT_FLAGS))
        compile(source,'generated_regression.py','exec')
        self.assertIn('test_each_minimum_single_change_repair',source)
    def test_investigation_has_diff(self):
        x=complete_investigation(record(DEFAULT_FLAGS))
        self.assertIn('root_cause_diff',x)
