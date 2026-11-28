# Rootnote v0.6 — Open-source & Deployment Edition

**Toggle Wars 2026 — Track 03 primary; other tracks are optional only if fully proven.**

> Status: runnable, tested local application with optional self-hosted Flagsmith SDK read adapter, an approval-gated local repair workflow and a documented CLI skill. Live Flagsmith writes, actual coding-agent execution, full external-app replay, and prize eligibility remain **unverified** here. All default captures are synthetic.

## The product

A user experiences a failing checkout. The developer can capture the actual values served by self-hosted Flagsmith (after configuring an environment key), reproduce the failure in a deterministic sample app, compare it with a healthy reference, exhaustively test the **16 relevant combinations**, identify minimal conditions that produce failure, and verify individually tested minimal repairs. A human-approved workflow can then apply a reviewed change to the **local fixture** or — only with explicit opt-in — a localhost Flagsmith test instance, and read back the outcome.

This is **not** general purpose production debugging: only the included sample checkout has an acceptance-test adapter.

## Start

Requires Python 3.10+. Default mode uses no external dependencies or credentials.

```bash
python3 -m unittest discover -s tests -v
python3 server.py
# Visit http://localhost:8765
```

Use tabs: **Incident overview → Replay laboratory → Root-cause diff → Counterfactual matrix → Investigation agent → Evidence receipt**.

## Proof Laboratory (v0.4)

New **Proof laboratory** tab and `GET /api/proof`: runs five falsifiable checks: repeated reproduction, healthy baseline, minimality witnesses, negative controls, and re-tested repairs. If any fails, the certificate becomes `inconclusive`. A demonstrated failure signature must survive removing an unrelated flag and disappear when any necessary flag is removed.

This is **an ensemble of checks, not multiple AI models**. All five checks share the same sample test engine and are **not independent statistical evidence**. RAG is deliberately not included: there is no real incident-log/document corpus to retrieve from. Add retrieval only after connecting genuine repo/runbook material with source citations and conflict handling.

### What is actually proven

- **Proven in the bundled demo:** sample checkout, exact 4-flag counterfactual search, minimum repair retests, negative controls, repeatability.
- **Not proven:** real-world production root cause, browser session replay, remote Flagsmith integration, self-hosted Docker integration, actual AI-agent run, prize eligibility or winning.

### Three-minute demo pitch

- 0:00–0:30: Show one checkout failing while another passes.
- 0:30–1:10: Capture flag values (live only after the integration is verified).
- 1:10–1:55: Run the Proof Laboratory and explain the unrelated retry flag.
- 1:55–2:35: Select a tested repair, approve it, and observe a passing local checkout.
- 2:35–3:00: Export a regression test and show how developers can reproduce the finding.

## Main demo workflow

1. Capture demo incident; see `CHECKOUT-502`.
2. Replay, compare healthy and failed, inspect all 16 combinations.
3. Select **Investigation agent** and run its deterministic tool chain. It executes the comparison and tests; it does **not** fake an LLM invocation.
4. Generate repair plan; review its exact flag change and command.
5. Optionally click **Ask local AI analyst** after starting Ollama with `ollama serve` and pulling `llama3.2`. It selects among verified repairs but cannot authorize changes. Click **Approve exact plan**, then **Apply approved plan + verify**. It changes **only local fixture** by default. Observe `CHECKOUT-200` and independently read the new state.
6. Export the original regression test from the failure snapshot before changing state, or recapture the failing fixture to export it again.

## Track-specific value

- **Track 03:** Reusable capture/replay format + self-hosted SDK identity connector, counterfactual analyzer, UI, test export. **To qualify strongly:** start the official self-hosted Flagsmith Docker stack and demonstrate a live read, plus package this adapter for third-party apps.
- **Track 04:** `skill/rootnote-investigator/SKILL.md` describes a full CLI-based investigation, read-only diagnosis, human-approved change and re-verification; CLI v2 references are documented. **To qualify strongly:** run the skill with a coding agent against self-hosted Flagsmith and record genuine token usage.
- **Track 02:** `agent.py` provides tool-driven analysis with approval and CLI-backed repair of a loopback Flagsmith instance. It includes an optional **local Ollama** model-assisted investigator that chooses only from repairs already verified by deterministic tools; install and run Ollama locally to exercise it. This model call has not been live-tested here (unit tests mock the model). For a strong Track 02 entry, prove real model execution, show real Flagsmith CLI/API calls, and show an authorized change + read-back. The deterministic fallback is not itself an LLM agent.
- **Track 01:** Not targeted; a real A/B experiment is not included.

## Self-hosted setup

Follow [Flagsmith's official Docker guide](https://docs.flagsmith.com/deployment-self-hosting/hosting-guides/docker). Configure flags `checkout_v2`, `payment_route` (`stable` or `beta`), `fraud_guard`, `retry_enabled`. Set:

```bash
export FLAGSMITH_API_BASE=http://127.0.0.1:8000/api/v1
export FLAGSMITH_ENVIRONMENT_KEY=your_sdk_environment_key
export FLAGSMITH_IDENTITY=demo-customer-17
python3 server.py
```

Click **Capture from Flagsmith**. The read-only SDK request evaluates the identity. The CLI offers independent checks:

```bash
export FLAGSMITH_API_URL=http://127.0.0.1:8000/api/v1
export FLAGSMITH_SDK_API_URL=http://127.0.0.1:8000/api/v1
export FLAGSMITH_ENVIRONMENT=your_sdk_environment_key
flagsmith eval --identity demo-customer-17 --json
```

Remote repair is **off** by default. To permit a specific human-approved write against a loopback self-hosted **test** environment only, set `ROOTNOTE_ALLOW_LIVE_WRITES=1` before starting the server and ensure the CLI is authenticated. The app refuses non-loopback API addresses. Updates to shared feature defaults can affect other identities; always use disposable demo projects and check the audience before approval. Exact CLI behavior must be manually verified with the installed CLI version.

## Safety and limitations

- Capture uses pseudonymous identities. Do not record screenshots with credentials.
- The fixture checkout fails if `checkout_v2=true && payment_route='beta' && fraud_guard=false`.
- Minimum sets are **relative to the declared healthy baseline** and constrained to 4 flags.
- A verified local repair is **not a proven production remedy**.
- Backend stores state in memory only; refreshing the server loses data.
- The browser UI is intended for localhost and must not be publicly deployed without authentication, CSRF protections, and hardening.
- A plan is single-use, expires after 5 minutes, and is invalidated when the snapshot changes.

## 3-minute demo outline

- 0:00–0:25: Show problem: same app, checkout fails for one evaluated flag state.
- 0:25–1:00: Flagsmith live evaluation and local capture (only if configured and verified).
- 1:00–1:45: Compare, replay and minimize to 3-flag failure signature; show irrelevant retry flag.
- 1:45–2:25: Generate explicit repair plan; approve and verify. Explain live vs fixture mode honestly.
- 2:25–3:00: Execute real CLI-based Agent Skill and show regression-test evidence (once independently validated).

## Sources

- https://flagsmith.github.io/flagsmith-cli/evaluate/
- https://github.com/Flagsmith/flagsmith-cli
- https://docs.flagsmith.com/deployment-self-hosting/hosting-guides/docker
- https://www.wemakedevs.org/hackathons/flagsmith/rules


## New: real executable-test adapters (v0.5)

In addition to the built-in deterministic simulator, Rootnote can invoke **developer-supplied executable test commands** across flag configurations. It runs without a shell, passes a JSON mapping of flag values in `ROOTNOTE_FLAGS_JSON`, parses `{"ok": true|false, "code": "..."}`, repeats tests, searches all changed combinations within a bounded limit, verifies minimality witnesses, checks minimum repairs, and emits a SHA-256 receipt and regression test.

```bash
python3 rootnote_cli.py adapters/checkout.json --output artifacts/investigation.json --generate-test tests/test_generated_incident.py
python3 -m unittest tests/test_generated_incident.py -v
```

`adapters/checkout.json` describes the baseline, incident, and argv test command. Replace `adapters/sample_app.py` with a real test command in a project you control. **Do not run untrusted scenario files**: commands execute on your machine. The bundled executable sample remains synthetic. Only the bounded tested configurations are verified, not production causality.

New dashboard tab **App test adapter** calls `GET /api/external-proof` using the trusted bundled scenario. We deliberately do not permit browser clients to upload arbitrary shell commands.

### Evidence needed for a serious Track 3 submission

1. Boot self-hosted Flagsmith Docker and demonstrate flags returned for a real identity.
2. Wire the sample application or a genuine project to evaluated Flagsmith values.
3. Run the executable adapter and retain the evidence receipt and passing generated regression test.
4. Publish a short uncut video and one-command clean setup; verify with a new clone.
5. Treat the Track 2/4 modules as supporting material until their real model/CLI workflows have been executed and benchmarked.


## New in 0.6: product reliability and distribution

- **Single-operator HTTP Basic Auth** when `ROOTNOTE_ACCESS_PASSWORD` is set; remote binding fails closed without a password. Public traffic must terminate HTTPS at an external proxy.
- **CSRF Origin protection** for mutating requests; JSON no-store / no-sniff response headers.
- **SQLite capture history** stored on disk with configurable retention. APIs: `GET /api/history` and `GET /api/history/<id>`; API access is authenticated when enabled.
- **JUnit XML export** (`--junit`) for CI, alongside JSON receipt and generated regression test.
- **Dockerfile and private Compose stack** with non-root service and persistent volume.
- **Mobile-responsive dashboard usability**: scrollable touch-target navigation; works in mobile browsers, with native-app support not claimed.

### CI evidence

```bash
python3 rootnote_cli.py adapters/checkout.json --output artifacts/investigation.json --junit artifacts/matrix.xml --generate-test tests/test_generated_incident.py
python3 -m unittest discover -s tests -v
```

See [DEPLOYMENT.md](DEPLOYMENT.md) for limitations, HTTPS deployment, mobile use, and Flagsmith integration.

### Critical limitations

- Public multi-user SaaS is **not** supported. HTTP Basic Auth is a private-workspace gate, not multi-tenant access.
- The default executable scenario is still synthetic; live self-hosted Flagsmith has not been executed here.
- The server does not run arbitrary third-party web apps automatically. It executes trusted developer-authored adapters; don't let untrusted visitors upload commands.
- No physical phone testing or external hosted deployment has been performed.
- No arbitrary production repair is proved by these demo checks.

### Replay two evaluated Flagsmith identities

Configure your self-hosted SDK API URL and environment key using the variables in
`.env.example`. In the demo environment, create four flags with the names in
`adapters/checkout.json`, then configure two synthetic identities to match its
healthy and failing configurations. Set `payment_route` as a remote config value.

```bash
python3 rootnote_cli.py adapters/checkout.json \
  --flagsmith-identities checkout-healthy checkout-affected \
  --output artifacts/identity-investigation.json \
  --generate-test tests/test_identity_incident.py \
  --junit artifacts/identity-matrix.xml
```

The CLI requests evaluated values for both identities, validates them against
the scenario's declared flag types, and supplies them to the executable external
checkout test. The report marks the source as `flagsmith-identity-api` and records
the tested values without recording the SDK environment key or the identity names.
This workflow recommends repairs without changing the Flagsmith environment.

The executable adapter matches the original failing outcome code when deriving
minimal incident signatures. A different error can rule out reproduction of
the original incident, but it never qualifies as a passing repair. Use distinct
outcome codes for business failures you need to tell apart.
