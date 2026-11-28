# Rootnote

**Find the feature flag that broke it, and prove what fixes it.**

When something fails and many flags could be responsible, Rootnote runs *your own test* against every combination of those flags, reports the smallest set of flags that causes the failure, retests every candidate fix, and writes a regression test you can keep. Python 3 only, no dependencies.

Built for the Toggle Wars hackathon, Track 3 (build on open source Flagsmith).

## Run it

```bash
git clone https://github.com/CosmicMagnetar/rootnote
cd rootnote
python3 server.py            # open http://localhost:8765
python3 -m unittest discover -s tests   # 58 offline tests (+2 live Flagsmith tests when it is running)
```

The site opens on a landing page. **Open the app** starts the investigation tool.

## Use it on your own app

A *scenario* is a JSON file in `scenarios/` (or use **Your tests** in the app, which writes the file for you):

```json
{
  "schema_version": 1,
  "name": "Checkout returns 502",
  "command": ["python3", "scenarios/apps/rootnote_wrap.py", "--", "pytest", "-x", "tests/test_checkout.py"],
  "healthy": {"new_checkout": false, "route": "stable"},
  "failing": {"new_checkout": true,  "route": "beta"}
}
```

- Up to 8 flags. Values can be on/off, numbers or text. The healthy and failing value of a flag must be the same kind.
- Rootnote runs `command` (no shell, from the project folder) once per combination of the flags that differ, three times each, with the values in `ROOTNOTE_FLAGS_JSON` (all flags as JSON) and `ROOTNOTE_FLAG_<NAME>` (one variable per flag).
- The command either prints one JSON line `{"ok": false, "code": "502", "message": "..."}` or is wrapped with `scenarios/apps/rootnote_wrap.py`, where exit code 0 means pass and anything else means fail. That wrapper makes any existing test (pytest, npm, curl) usable without code changes.

Four built-in scenarios show different failure shapes: three flags that must align (checkout), two flags that interact (search), one culprit hidden among five (notifications) and two independent causes that need two changes to fix (signup).

## What you get

| Page | What it does |
| --- | --- |
| Overview | Flip flags and run the real test; summary numbers from the full investigation |
| Reproduce | Runs healthy and failing settings three times each to show the failure is repeatable |
| What changed | Which flags differ and the smallest set that is enough to break it |
| All combinations | Graph of every combination coloured by real results; orange lines show where it tips over |
| Double-check | Checks the evidence can fail: repeatability, steadiness, minimality, retested fixes |
| Fix it | Verified fixes, suggested Flagsmith CLI commands (never run for you), a retest button, a downloadable regression test |
| Your tests | List, add and delete scenarios |
| Flagsmith | Compare two real customers using flag values read from a self-hosted Flagsmith |
| Report | Summary, fingerprint and the full record as JSON |
| Contribute | Prefilled GitHub issues and the developer quick start |

## Flagsmith

```bash
docker compose -f docker-compose.flagsmith.yml up -d        # self-hosted Flagsmith + Postgres
python3 scripts/seed_flagsmith.py checkout               # creates the project, flags and two customers
set -a; . ./.env.flagsmith; set +a                       # FLAGSMITH_API_BASE and FLAGSMITH_ENVIRONMENT_KEY
python3 server.py
```

On the **Flagsmith** page enter one identity that works and one that fails. Rootnote reads each identity's flag values (read only) and runs your scenario's test on both. Writes to Flagsmith are off unless `ROOTNOTE_ALLOW_LIVE_WRITES=1`.

## What it proves, and what it does not

Results hold for the flag combinations that were tested, using the command you supplied. Rootnote does not prove causality outside your test, a passing regression test is not production safety, and it never infers a cause from correlation. The built-in scenarios are small example apps, not real incidents. Live Flagsmith capture is verified by `tests/test_live_flagsmith.py`, which runs only when a seeded Flagsmith is up (it is skipped otherwise). Flagsmith writes remain untested.

## Security

Scenario commands run on the machine hosting Rootnote. Custom commands are enabled only when the server is bound to localhost, or when `ROOTNOTE_ALLOW_CUSTOM=1` is set. Binding to a public address requires `ROOTNOTE_ACCESS_PASSWORD`. Only run commands you trust.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The most useful contribution is a new scenario: an app under `scenarios/apps/`, a JSON file, and an entry in `tests/test_scenarios.py`.
