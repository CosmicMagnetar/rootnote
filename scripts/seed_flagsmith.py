"""Seed a local self-hosted Flagsmith with a scenario's flags and two customers.

    docker compose -f docker-compose.flagsmith.yml up -d
    python3 scripts/seed_flagsmith.py [scenario-id]      # default: checkout

Creates (or reuses) an admin user, organisation and project, one Flagsmith feature per scenario flag
(set to the healthy value) and two identities: <id>-healthy (healthy values) and <id>-failing
(identity overrides with the failing values). Prints the environment variables Rootnote needs and
writes them to .env.flagsmith. Standard library only.
"""
from __future__ import annotations
import json, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scenarios  # noqa: E402

BASE = "http://localhost:8000/api/v1"
EMAIL, PASSWORD = "rootnote@example.com", "rootnote-local-only-1"


def call(method, path, body=None, token=None, env_key=None, ok=(200, 201, 204)):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token: headers["Authorization"] = "Token " + token
    if env_key: headers["X-Environment-Key"] = env_key
    req = urllib.request.Request(BASE + path, method=method, headers=headers, data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read()
        try: data = json.loads(raw)
        except Exception: data = {"raw": raw[:300].decode("utf-8", "replace")}
        if e.code in ok: return e.code, data
        raise SystemExit(f"{method} {path} -> {e.code}: {data}")


def wait_ready():
    for _ in range(60):
        try:
            urllib.request.urlopen("http://localhost:8000/health", timeout=3).read()
            return
        except Exception:
            time.sleep(2)
    raise SystemExit("Flagsmith did not become ready on http://localhost:8000. Is the container running?")


def login():
    call("POST", "/auth/users/", {"email": EMAIL, "first_name": "Rootnote", "last_name": "Local", "password": PASSWORD, "re_password": PASSWORD}, ok=(200, 201, 400))
    _, data = call("POST", "/auth/login/", {"email": EMAIL, "password": PASSWORD})
    return data["key"]


def main():
    sid = sys.argv[1] if len(sys.argv) > 1 else "checkout"
    sc = scenarios.load(sid)
    healthy, failing = sc["healthy"], sc["failing"]
    wait_ready()
    token = login()
    _, orgs = call("GET", "/organisations/", token=token)
    org = next((o for o in orgs.get("results", []) if o["name"] == "Rootnote"), None) or call("POST", "/organisations/", {"name": "Rootnote"}, token=token)[1]
    _, projs = call("GET", f"/projects/?organisation={org['id']}", token=token)
    projs = projs if isinstance(projs, list) else projs.get("results", [])
    name = f"rootnote-{sid}"
    proj = next((p for p in projs if p["name"] == name), None) or call("POST", "/projects/", {"name": name, "organisation": org["id"]}, token=token)[1]
    _, envs = call("GET", f"/environments/?project={proj['id']}", token=token)
    envs = envs if isinstance(envs, list) else envs.get("results", [])
    env = envs[0] if envs else call("POST", "/environments/", {"name": "Development", "project": proj["id"]}, token=token)[1]
    env_key = env["api_key"]

    _, feats = call("GET", f"/projects/{proj['id']}/features/?page_size=100", token=token)
    existing = {f["name"]: f for f in feats.get("results", [])}
    for flag, value in healthy.items():
        if flag in existing: continue
        if isinstance(value, bool):
            call("POST", f"/projects/{proj['id']}/features/", {"name": flag, "default_enabled": value, "type": "STANDARD"}, token=token)
        else:
            call("POST", f"/projects/{proj['id']}/features/", {"name": flag, "default_enabled": True, "initial_value": str(value), "type": "STANDARD"}, token=token)
    _, feats = call("GET", f"/projects/{proj['id']}/features/?page_size=100", token=token)
    feature_id = {f["name"]: f["id"] for f in feats["results"]}

    # Healthy customer uses the project defaults. Failing customer gets identity overrides.
    healthy_id, failing_id = f"{sid}-healthy", f"{sid}-failing"
    call("POST", f"/environments/{env_key}/identities/", {"identifier": healthy_id}, token=token, ok=(200, 201, 400))
    code, created = call("POST", f"/environments/{env_key}/identities/", {"identifier": failing_id}, token=token, ok=(200, 201, 400))
    _, lst = call("GET", f"/environments/{env_key}/identities/?q={failing_id}", token=token)
    ident = next(i for i in lst["results"] if i["identifier"] == failing_id)
    _, current = call("GET", f"/environments/{env_key}/identities/{ident['id']}/featurestates/", token=token)
    have = {fs["feature"] if isinstance(fs["feature"], int) else fs["feature"]["id"]: fs for fs in (current if isinstance(current, list) else current.get("results", []))}
    for flag, value in failing.items():
        fid = feature_id[flag]
        body = {"feature": fid, "enabled": bool(value) if isinstance(value, bool) else True, "environment": env["id"]}
        if not isinstance(value, bool):
            body["feature_state_value"] = str(value)
        if fid in have:
            call("PUT", f"/environments/{env_key}/identities/{ident['id']}/featurestates/{have[fid]['id']}/", body, token=token)
        else:
            call("POST", f"/environments/{env_key}/identities/{ident['id']}/featurestates/", body, token=token)

    lines = [f"export FLAGSMITH_API_BASE={BASE}", f"export FLAGSMITH_ENVIRONMENT_KEY={env_key}"]
    (ROOT / ".env.flagsmith").write_text("\n".join(lines) + "\n")
    print(f"Seeded scenario '{sid}' in Flagsmith project '{name}'.")
    print(f"Customers: {healthy_id} (healthy), {failing_id} (failing)")
    print("Admin UI: http://localhost:8000  login", EMAIL, "/", PASSWORD)
    print("\n".join(lines))
    print("Written to .env.flagsmith  (run: source .env.flagsmith && python3 server.py)")


if __name__ == "__main__":
    main()
