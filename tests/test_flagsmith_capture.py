"""Exercise the identity API contract and verify captured flags drive replay."""
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from adapter import read_scenario, analyze_scenario

SCENARIO = Path(__file__).resolve().parents[1] / "adapters" / "checkout.json"


class IdentityReplayTest(unittest.TestCase):
    @patch.dict("os.environ", {"FLAGSMITH_ENVIRONMENT_KEY": "fixture-key"})
    @patch("flagsmith_capture.urlopen")
    def test_evaluations_drive_executable_replay(self, urlopen):
        fixture = read_scenario(SCENARIO)
        healthy = fixture["healthy"]
        incident = {**fixture["failing"], "retry_enabled": False}

        def respond(request, timeout):
            self.assertEqual(request.get_header("X-environment-key"), "fixture-key")
            parsed = urlsplit(request.full_url)
            self.assertTrue(parsed.path.endswith("/identities/"))
            identity = parse_qs(parsed.query)["identifier"][0]
            flags = {"healthy customer": healthy, "affected customer": incident}[identity]
            rows = [
                {"feature": {"name": name}, "enabled": value if type(value) is bool else True,
                 "feature_state_value": value if isinstance(value, str) else None}
                for name, value in flags.items()
            ]
            return io.BytesIO(json.dumps({"flags": rows}).encode())

        urlopen.side_effect = respond
        report = analyze_scenario(SCENARIO, identities=("healthy customer", "affected customer"))
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(report["snapshot_source"], "flagsmith-identity-api")
        self.assertEqual(report["status"], "verified_in_test_space")
        self.assertEqual(report["configuration_count"], 8)
        self.assertEqual(report["failing"], incident)
        self.assertEqual(len(report["minimum_repairs"]), 3)
