import unittest
from engine import DEFAULT_FLAGS,BASELINE,record
from proof import proof_report

class TestProof(unittest.TestCase):
    def test_default_sample_proven(self):
        p=proof_report(record(DEFAULT_FLAGS))
        self.assertEqual(p['status'],'sample_verified')
        self.assertTrue(all(c['passed'] for c in p['checks']))
        self.assertEqual(len(p['minimal_witnesses']),1)
        self.assertEqual(set(p['minimal_witnesses'][0]['signature']),{'checkout_v2','payment_route','fraud_guard'})
        self.assertEqual(p['negative_controls'][0]['flag'],'retry_enabled')
    def test_healthy_case_inconclusive(self):
        self.assertEqual(proof_report(record(BASELINE))['status'],'inconclusive')
    def test_nondeterministic_runner_inconclusive(self):
        calls=[0]
        def unstable(flags):
            calls[0]+=1
            return {'ok':calls[0]%2==0,'code': 'CHECKOUT-502' if calls[0]%2 else 'CHECKOUT-200'}
        self.assertEqual(proof_report(record(DEFAULT_FLAGS),runner=unstable)['status'],'inconclusive')
    def test_bad_repetitions(self):
        with self.assertRaises(ValueError):proof_report(record(DEFAULT_FLAGS),repeats=0)
        with self.assertRaises(ValueError):proof_report(record(DEFAULT_FLAGS),repeats=21)
    def test_source_is_labeled(self):
        self.assertEqual(proof_report(record(DEFAULT_FLAGS))['source'],'fixture')

if __name__=='__main__':unittest.main()
