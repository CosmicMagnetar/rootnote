import unittest
from engine import DEFAULT_FLAGS, record
from agent import investigate_incident,create_plan,approve_plan,apply_plan,PLANS

class AgentTest(unittest.TestCase):
    def setUp(self):
        PLANS.clear()
        self.snap=record(DEFAULT_FLAGS)
    def test_agent_traces_real_tools(self):
        x=investigate_incident(self.snap)
        self.assertEqual(x['status'],'fix_available')
        self.assertEqual(len(x['tool_trace']),3)
        self.assertFalse(x['model_used'])
    def test_approval_required(self):
        p=create_plan(self.snap)
        with self.assertRaisesRegex(ValueError,'approval'):
            apply_plan(p['plan_id'],self.snap)
    def test_approved_local_repair(self):
        p=create_plan(self.snap)
        approve_plan(p['plan_id'],self.snap)
        result=apply_plan(p['plan_id'],self.snap)
        self.assertTrue(result['verified'])
        self.assertEqual(result['mode'],'local-fixture')
        self.assertNotEqual(result['before'],result['after'])
    def test_stale_plan_rejected(self):
        p=create_plan(self.snap)
        snap=record({**DEFAULT_FLAGS,'checkout_v2':False})
        with self.assertRaisesRegex(ValueError,'changed'):
            approve_plan(p['plan_id'],snap)
    def test_cannot_reapply(self):
        p=create_plan(self.snap)
        approve_plan(p['plan_id'],self.snap)
        apply_plan(p['plan_id'],self.snap)
        with self.assertRaisesRegex(ValueError,'Unknown'):
            apply_plan(p['plan_id'],self.snap)
    def test_live_mode_rejects_fixture(self):
        p=create_plan(self.snap,live=True)
        approve_plan(p['plan_id'],self.snap)
        with self.assertRaisesRegex(ValueError,'live Flagsmith'):
            apply_plan(p['plan_id'],self.snap)

if __name__=='__main__':unittest.main()

class ModelTest(unittest.TestCase):
    def setUp(self):
        self.snap=record(DEFAULT_FLAGS)
    def test_model_only_selects_verified_repairs(self):
        from agent import model_assisted_explanation
        answer=model_assisted_explanation(self.snap,ask=lambda prompt:'{"selected_index":0,"rationale":"reproduced"}')
        self.assertTrue(answer['model_used'])
        self.assertEqual(answer['verified_repair']['verified_result']['code'],'CHECKOUT-200')
    def test_model_unverified_choice_rejected(self):
        from agent import model_assisted_explanation
        with self.assertRaisesRegex(ValueError,'unverified'):
            model_assisted_explanation(self.snap,ask=lambda prompt:'{"selected_index":999,"rationale":"fake"}')
