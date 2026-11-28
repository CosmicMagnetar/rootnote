import json, shutil, tempfile, unittest
from pathlib import Path
import scenarios
from adapter import AdapterError

EXPECTED = {
    'checkout': ([['checkout_v2', 'payment_route', 'fraud_guard']], 1),
    'search-stale': ([['semantic_search', 'result_cache']], 1),
    'push-notifications': ([['push_v2']], 1),
    'signup-blocked': ([['new_onboarding', 'email_verification'], ['bot_shield', 'rate_limit']], 2),
}


class BuiltIns(unittest.TestCase):
    def test_all_four_are_listed(self):
        ids = {s['id'] for s in scenarios.list_all() if s['builtin']}
        self.assertTrue(set(EXPECTED) <= ids)

    def test_each_scenario_is_verified_with_expected_shape(self):
        for sid, (minimal, repair_size) in EXPECTED.items():
            with self.subTest(sid=sid):
                r = scenarios.analyze(sid)
                self.assertEqual(r['status'], 'verified_in_test_space')
                self.assertEqual(sorted(sorted(m) for m in r['minimal_failure_signatures']), sorted(sorted(m) for m in minimal))
                self.assertTrue(r['minimum_repairs'])
                self.assertTrue(all(len(x['changes']) == repair_size for x in r['minimum_repairs']))

    def test_run_once_uses_the_real_command(self):
        s = scenarios.get('search-stale')
        bad = scenarios.run_once('search-stale', s['failing'])
        good = scenarios.run_once('search-stale', s['healthy'])
        self.assertFalse(bad['ok']); self.assertEqual(bad['code'], 'SEARCH-STALE')
        self.assertTrue(good['ok']); self.assertEqual(good['code'], 'SEARCH-200')

    def test_run_once_rejects_untested_values_and_missing_flags(self):
        with self.assertRaises(AdapterError):
            scenarios.run_once('search-stale', {'semantic_search': True})
        flags = dict(scenarios.get('search-stale')['healthy']); flags['index_shards'] = 99
        with self.assertRaises(AdapterError):
            scenarios.run_once('search-stale', flags)

    def test_regression_file_runs(self):
        code = scenarios.regression('push-notifications')
        self.assertIn('class RootnoteIncidentRegression', code)
        ns = {'__file__': str(Path(scenarios.DIR) / 'x.py')}
        compile(code, 'regression.py', 'exec')

    def test_bad_ids_are_rejected(self):
        for bad in ('../etc/passwd', 'a/b', '', 'UPPER', '.hidden'):
            with self.subTest(bad=bad), self.assertRaises((AdapterError, KeyError)):
                scenarios.get(bad)

    def test_builtins_cannot_be_deleted(self):
        with self.assertRaises(AdapterError):
            scenarios.delete('checkout')


class CustomScenarios(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.orig = scenarios.DIR
        scenarios.DIR = self.tmp

    def tearDown(self):
        scenarios.DIR = self.orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def payload(self, **kw):
        base = {'name': 'My app', 'command': 'python3 -S scenarios/apps/notify_app.py',
                'flags': [{'name': 'push_v2', 'healthy': 'off', 'failing': 'on'}, {'name': 'quiet_hours', 'healthy': 'off', 'failing': 'on'}]}
        base.update(kw); return base

    def test_disabled_without_permission(self):
        with self.assertRaises(AdapterError):
            scenarios.save(self.payload(), allow_commands=False)

    def test_save_then_analyze_a_new_app(self):
        s = scenarios.save(self.payload(), allow_commands=True)
        self.assertEqual(s['id'], 'my-app'); self.assertFalse(s['builtin'])
        # file lives in a temp dir; project_root falls back to that dir, so use an absolute command path
        data = json.loads((self.tmp / 'my-app.json').read_text())
        data['command'][-1] = str(Path(scenarios.ROOT) / 'scenarios/apps/notify_app.py')
        (self.tmp / 'my-app.json').write_text(json.dumps(data))
        r = scenarios.analyze('my-app')
        self.assertEqual(r['status'], 'verified_in_test_space')
        self.assertEqual(r['minimal_failure_signatures'], [['push_v2']])

    def test_validation_errors_are_plain(self):
        for bad in (self.payload(name=''), self.payload(flags=[]),
                    self.payload(flags=[{'name': 'a', 'healthy': 'off', 'failing': '5'}]),
                    self.payload(command=[]), self.payload(timeout_seconds=500)):
            with self.subTest(bad=bad), self.assertRaises(AdapterError):
                scenarios.save(bad, allow_commands=True)

    def test_delete_custom(self):
        scenarios.save(self.payload(), allow_commands=True)
        scenarios.delete('my-app')
        with self.assertRaises(KeyError):
            scenarios.get('my-app')

    def test_exit_code_wrapper_makes_any_command_a_test(self):
        cmd = ['python3', str(Path(scenarios.ROOT) / 'scenarios/apps/rootnote_wrap.py'), '--', 'python3', '-c',
               'import os,json,sys; f=json.loads(os.environ["ROOTNOTE_FLAGS_JSON"]); sys.exit(1 if f["x"] and f["y"] else 0)']
        scenarios.save(self.payload(name='Wrapped', command=cmd, flags=[{'name': 'x', 'healthy': 'off', 'failing': 'on'}, {'name': 'y', 'healthy': 'off', 'failing': 'on'}]), allow_commands=True)
        r = scenarios.analyze('wrapped')
        self.assertEqual(r['status'], 'verified_in_test_space')
        self.assertEqual(r['minimal_failure_signatures'], [['x', 'y']])


if __name__ == '__main__':
    unittest.main()
