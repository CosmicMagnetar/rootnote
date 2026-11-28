"""Runs only against a real self-hosted Flagsmith:
    docker compose -f docker-compose.flagsmith.yml up -d && python3 scripts/seed_flagsmith.py checkout
    set -a; . ./.env.flagsmith; set +a; python3 -m unittest tests.test_live_flagsmith
Skipped otherwise, so the normal suite stays offline."""
import os, unittest, urllib.request
import scenarios
from flagsmith_capture import capture_flags


def flagsmith_up():
    if not os.getenv("FLAGSMITH_ENVIRONMENT_KEY"):
        return False
    try:
        urllib.request.urlopen(os.getenv("FLAGSMITH_API_BASE", "http://localhost:8000/api/v1").split("/api/")[0] + "/health", timeout=2).read(1)
        return True
    except Exception:
        return False


@unittest.skipUnless(flagsmith_up(), "needs a running seeded Flagsmith and FLAGSMITH_ENVIRONMENT_KEY")
class LiveFlagsmith(unittest.TestCase):
    def test_flags_differ_per_customer_and_match_the_scenario(self):
        sc = scenarios.load("checkout")
        self.assertEqual(capture_flags("checkout-healthy", sc["healthy"]), sc["healthy"])
        self.assertEqual(capture_flags("checkout-failing", sc["healthy"]), sc["failing"])

    def test_rootnote_investigates_two_real_customers(self):
        r = scenarios.analyze("checkout", ("checkout-healthy", "checkout-failing"))
        self.assertEqual(r["snapshot_source"], "flagsmith-identity-api")
        self.assertEqual(r["status"], "verified_in_test_space")
        self.assertEqual(r["minimal_failure_signatures"], [["checkout_v2", "payment_route", "fraud_guard"]])
        self.assertEqual(len(r["minimum_repairs"]), 3)


if __name__ == "__main__":
    unittest.main()
