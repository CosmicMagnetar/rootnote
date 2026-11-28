#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo 'Step 1: existing test suite'
python3 -m unittest discover -s tests -q
echo 'Step 2: external runner, minimality and repair checks'
python3 rootnote_cli.py adapters/checkout.json --output artifacts/investigation.json --generate-test tests/test_generated_incident.py
echo 'Step 3: generated regression tests'
python3 -m unittest discover -s tests -p test_generated_incident.py -v
echo 'Evidence: artifacts/investigation.json'
echo 'For web UI: python3 server.py and open http://localhost:8765'
