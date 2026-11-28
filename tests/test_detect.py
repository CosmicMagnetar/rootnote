import tempfile, unittest
from pathlib import Path
from unittest import mock
import scenarios
from adapter import AdapterError


class DetectCode(unittest.TestCase):
    def make(self, files):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        for name, text in files.items():
            p = Path(d.name) / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text)
        return d.name

    def test_finds_flag_names_across_sdk_styles_and_ignores_vendored_dirs(self):
        root = self.make({
            'app.py': 'if flags.is_feature_enabled("new_checkout"):\n    pass\nx = flags.get_feature_value(\'payment_route\')\n',
            'web/ui.ts': 'if (flagsmith.hasFeature("dark_mode")) {}\nconst v = flags["beta_banner"];\n',
            'node_modules/x.js': 'hasFeature("should_be_ignored")',
            'notes.txt': 'is_feature_enabled("not_code")',
        })
        r = scenarios.detect_code(root, allow=True)
        names = {f['name'] for f in r['flags']}
        self.assertEqual(names, {'new_checkout', 'payment_route', 'dark_mode', 'beta_banner'})
        self.assertTrue(all(f['where'] for f in r['flags']))

    def test_counts_uses_and_reports_location_not_content(self):
        root = self.make({'a.py': 'is_enabled("x1")\nis_enabled("x1")\n'})
        f = scenarios.detect_code(root, allow=True)['flags'][0]
        self.assertEqual((f['name'], f['seen']), ('x1', 2)); self.assertEqual(f['where'], ['a.py:1', 'a.py:2'])

    def test_refuses_when_not_allowed_or_missing_folder(self):
        with self.assertRaises(AdapterError): scenarios.detect_code('.', allow=False)
        with self.assertRaises(AdapterError): scenarios.detect_code('/definitely/not/here', allow=True)

    def test_limit_is_eight(self):
        root = self.make({'a.py': '\n'.join(f'is_enabled("flag_{i}")' for i in range(15))})
        self.assertEqual(len(scenarios.detect_code(root, allow=True)['flags']), 8)


class DetectFlagsmith(unittest.TestCase):
    def test_differing_flags_come_first_and_types_must_match(self):
        data = {'ok-user': {'a': False, 'b': 'stable', 'c': True, 'd': 5}, 'bad-user': {'a': True, 'b': 'beta', 'c': True, 'd': 'x'}}
        with mock.patch('flagsmith_capture.capture_all', side_effect=lambda i: data[i]):
            r = scenarios.detect_flagsmith('ok-user', 'bad-user')
        self.assertEqual([f['name'] for f in r['flags']], ['a', 'b', 'c'])   # d dropped: int vs text
        self.assertEqual([f['differs'] for f in r['flags']], [True, True, False])
        self.assertEqual(r['differ'], 2)


if __name__ == '__main__':
    unittest.main()
