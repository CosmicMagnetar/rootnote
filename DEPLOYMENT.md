# Deployment and mobile access

Rootnote is a Python web application; phones use the responsive browser UI. It is **not** a native Android/iOS app or an on-device feature-flag debugger. This server runs the counterfactual tests; the phone controls it through its web interface.

## Run locally

`python3 -m unittest discover -s tests -v && python3 server.py`

## Docker Compose private local deployment

Create `.env` with `ROOTNOTE_ACCESS_PASSWORD=<long unique random password>` (do not commit it). Then `docker compose up --build -d`. The default Compose file binds port 8765 to **127.0.0.1 only**. Access from the host at http://localhost:8765.

## Remote and phone deployment

To use on phones outside your computer, deploy the container to a server with a **HTTPS reverse proxy** (e.g. Caddy, nginx, or a hosting provider's managed HTTPS). Publish Rootnote through the proxy and set `ROOTNOTE_ACCESS_PASSWORD` to a strong password. The app uses HTTP Basic Authentication. Never expose its HTTP listener directly to the public Internet because Basic credentials must be transported over HTTPS. The server refuses a non-loopback bind when the password is not set. Configure an HTTPS domain, persistent volume mounted at `/data`, and `PORT=8765`, `ROOTNOTE_HOST=0.0.0.0`, `ROOTNOTE_DB_PATH=/data/rootnote.db`. Only one server instance is supported; approval plans and current incident remain per-process.

**Critical security:** This is a single-operator/private-workspace deployment, not public multi-tenant SaaS. It does not provide role-based access, per-user isolation, password rotation, production-grade audit, or a job sandbox. Keep `ROOTNOTE_ALLOW_LIVE_WRITES=0`. Do not serve arbitrary user-uploaded executable adapters. The CLI runner executes trusted code on the server.

## Self-hosted Flagsmith

Run Flagsmith separately following https://docs.flagsmith.com/deployment-self-hosting/hosting-guides/docker . Configure the SDK read environment variables as described in README. `localhost` inside the Rootnote container refers to that container, not your host; use a reachable container-service hostname and restrict it to your trusted network. Do not put any management API token in browser source. The current live identity adapter expects the four sample flags; arbitrary application debugging uses developer-defined executable scenarios.

## Data and backup

SQLite retains up to `ROOTNOTE_HISTORY_LIMIT` captures (default 100). Captures may contain flags and pseudonymous identifiers. Retention is bounded but deletion is not a privacy policy. Back up `/data/rootnote.db` if desired; protect the file because flag values can reveal internal configuration. Do not commit or publish this database.

## Mobile QA

Test 390px and 360px wide viewports; swipe the navigation horizontally, navigate all tabs, trigger local demo capture, inspect reports, approve a local repair, and download JSON. Cross-device appearance can vary; no physical phone device was available to validate this build.

## Share a read-only judging demo

Run `python3 public_demo.py` from the release folder. The service binds to
127.0.0.1:8767. It precomputes the synthetic external test report when it starts.
Its routes expose the bundled UI and fixture evidence. Live captures, agent
mutations, history and custom data are unavailable.

To share it temporarily from a machine with Cloudflare Tunnel installed:

```sh
cloudflared tunnel --protocol http2 --url http://127.0.0.1:8767
```

Keep both processes and the machine online. Quick Tunnel URLs change on
restart. For a stable URL, keep this same loopback demo service running under
your normal process supervisor and route a named tunnel or HTTPS reverse proxy
to port 8767. Keep the authentic Flagsmith workspace in a separate private
process, using the deployment instructions above.

On Docker Desktop, the Compose default SDK address targets a Flagsmith service
on the Mac through host.docker.internal. On Linux or a shared Compose network,
set FLAGSMITH_API_BASE to the actual reachable service address. The environment
key belongs only in the private workspace.
