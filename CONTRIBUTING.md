# Contributing to Rootnote

Thanks for helping. Rootnote is plain Python 3 with no dependencies, so setup is one command.

```bash
git clone https://github.com/CosmicMagnetar/rootnote
cd rootnote
python3 -m unittest discover -s tests   # should print OK
python3 server.py                       # http://localhost:8765
```

## The most useful contribution: a scenario

A scenario is a small app plus a JSON file that names its flags. It teaches Rootnote (and the tests) a new shape of failure.

1. Add an app to `scenarios/apps/` that reads `ROOTNOTE_FLAGS_JSON` and prints one JSON line: `{"ok": false, "code": "SOME-CODE", "message": "..."}`.
2. Add `scenarios/<id>.json` with `healthy` settings, `failing` settings and the `command` that runs your app. Set `"builtin": true` for examples we ship.
3. Add the expected smallest cause and fix size to `EXPECTED` in `tests/test_scenarios.py`.
4. Run the tests. Open a pull request.

No code? Use **Share this scenario** inside the app, or open a scenario issue. We will turn it into an example.

## Pull requests

- Keep changes small and focused. One idea per pull request.
- Add or update a test for any behaviour you change.
- The interface should stay usable without emojis, with keyboard navigation and visible focus.
- Do not add dependencies without discussing it in an issue first.

## Reporting bugs

Say what you ran (the scenario and command), what you expected and what happened. The **Report** page in the app can fill most of this in.

## Safety

Scenario commands run on the machine hosting Rootnote. Never expose a server that allows custom commands to people you do not trust. Custom commands are only enabled on localhost unless `ROOTNOTE_ALLOW_CUSTOM=1` is set.
