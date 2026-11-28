---
name: rootnote-investigator
description: Use the Flagsmith CLI to investigate a failing application identity, compare evaluated flag states, find a minimal reproduced failure, and verify a human-approved repair with a reproducible Rootnote receipt. Includes fail-closed checks and concise output.
---

# Rootnote Investigator — complete Flagsmith incident workflow

**Do not claim a root cause unless a real acceptance test reproduces the reported failure.** This distribution includes a deterministic example checkout; connect a real test adapter for other applications.

## Inputs

- An incident identity, Flagsmith environment and optional identity traits.
- Rootnote project root and a known-healthy reference snapshot.
- `flagsmith` CLI v2, self-hosted Flagsmith with SDK + API URLs configured.

## Steps

1. **Preflight.** Run `flagsmith --version` and `flagsmith config --json` (omit credentials and secrets from logs). Ensure the environment is the intended self-hosted test project. Never silently switch to production.
2. **Observe actual targeting.** `flagsmith eval --identity demo-customer-17 --json` or, for shorter output, `flagsmith eval --identity demo-customer-17 --jq '.flags'` after confirming the JSON shape. If traits matter, repeat `--trait key=value`; do not `--persist` unless required and approved. An unresolved identity or unavailable CLI means STOP, not "pass".
3. **Capture.** With `FLAGSMITH_API_BASE` and `FLAGSMITH_ENVIRONMENT_KEY` set locally, run `python3 skill/rootnote-investigator/scripts/investigate.py --live --json`. Confirm source is `flagsmith-selfhosted` and the evaluation matches the CLI. If not, STOP and explain mismatch. Never treat local fixture output as live evidence.
4. **Reproduce and minimize.** Read `reproduced`, `minimal_failure_sets`, `root_cause_diff.minimum_repairs`, and matrix length. If the reproduction fails, do not recommend changing a flag.
5. **Propose.** Present one minimal verified repair, the precise `flagsmith flag update <feature> --enable|--disable` command if it is a supported boolean change, and potential blast radius. Do not claim the repair fixes arbitrary apps or all identities.
6. **Ask human approval.** Explain environment, flag, old and new values, and test evidence. No production writes in unattended mode. After explicit approval, the operator may apply the reviewed change, ideally using Rootnote's local-only gate or manually in the test dashboard.
7. **Verify.** Re-evaluate the same identity with `flagsmith eval --identity ... --json`, capture another Rootnote snapshot, rerun the acceptance test, and compare the result to the old receipt. If unexpected identities might be affected, test them too.
8. **Report.** Output the evidence receipt, exact observed outcomes, and whether the state was *read-only*, *approved and changed*, or *inconclusive*. Do not invent token savings. Measure token usage from the agent harness, if available.

## Run the reproducible offline demo

```bash
python3 -m unittest discover -s tests -v
python3 skill/rootnote-investigator/scripts/investigate.py --fixture examples/failing-capture.json --json
```

## Concise report template

- Source, environment, pseudonymous identity
- Reproduced: yes/no, failing code
- Minimum observed flag conditions: `flag=value`
- Verified repair: smallest tested change; number of test runs
- CLI evaluation: matched/mismatched/unavailable
- Approval: requested/granted/not granted
- Read-back: before/after with observed test result
- Limitations: small deterministic app; external app adapter required

## Token efficiency

Use `--json` and `--jq` to select relevant fields rather than sending large configuration dumps. Keep raw evidence in JSON files and report a short summary. Token counts require actual harness measurement, not assumptions.


## Executable acceptance test verification (Track 3)

Run `python3 rootnote_cli.py adapters/checkout.json --output artifacts/investigation.json --generate-test tests/test_generated_incident.py`. This invokes an executable test command with bounded flag combinations and produces a SHA-256 evidence receipt. Run `python3 -m unittest tests/test_generated_incident.py -v`. Do **not** say an external customer application was tested when this is the synthetic bundled checkout. Reject inconclusive findings. Only propose changes backed by a passing test and require approval before any Flagsmith mutation.
