"""Read evaluated Flagsmith flags for an identity and validate scenario types."""
import json
import os
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def capture_flags(identity, expected):
    key = os.getenv("FLAGSMITH_ENVIRONMENT_KEY", "").strip()
    if not key:
        raise ValueError("Set FLAGSMITH_ENVIRONMENT_KEY before capturing Flagsmith evaluations.")
    base = os.getenv("FLAGSMITH_API_BASE", "http://localhost:8000/api/v1").rstrip("/")
    query = urlencode({"identifier": identity})
    request = Request(
        f"{base}/identities/?{query}",
        headers={"X-Environment-Key": key, "Accept": "application/json"},
    )
    with urlopen(request, timeout=5) as response:
        payload = json.load(response)
    rows = payload.get("flags") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("Flagsmith response did not contain a flag list.")

    resolved = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid Flagsmith flag row.")
        feature = row.get("feature")
        name = feature.get("name") if isinstance(feature, dict) else feature
        if not isinstance(name, str) or name not in expected:
            continue
        if name in resolved:
            raise ValueError(f"Duplicate Flagsmith flag: {name}")
        sample = expected[name]
        enabled = row.get("enabled")
        if type(enabled) is not bool:
            raise ValueError(f"Flagsmith flag {name} has no boolean enabled state.")
        value = row.get("feature_state_value")
        if type(sample) is bool:
            value = enabled
        elif name == "payment_route" and value is None:
            value = "beta" if enabled else "stable"
        elif isinstance(value, str) and type(sample) in (int, float):
            value = type(sample)(value)
        if type(value) is not type(sample):
            raise ValueError(f"Flagsmith flag {name} does not match its scenario type.")
        resolved[name] = value
    missing = expected.keys() - resolved.keys()
    if missing:
        raise ValueError("Flagsmith is missing required flags: " + ", ".join(sorted(missing)))
    return {name: resolved[name] for name in expected}


def capture_all(identity):
    """Every flag Flagsmith serves this identity: booleans for on/off flags, text or numbers for remote-config flags."""
    key = os.getenv("FLAGSMITH_ENVIRONMENT_KEY", "").strip()
    if not key:
        raise ValueError("Set FLAGSMITH_ENVIRONMENT_KEY before reading Flagsmith.")
    base = os.getenv("FLAGSMITH_API_BASE", "http://localhost:8000/api/v1").rstrip("/")
    request = Request(f"{base}/identities/?{urlencode({'identifier': identity})}",
                      headers={"X-Environment-Key": key, "Accept": "application/json"})
    with urlopen(request, timeout=5) as response:
        payload = json.load(response)
    rows = payload.get("flags") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("Flagsmith response did not contain a flag list.")
    out = {}
    for row in rows:
        feature = row.get("feature")
        name = feature.get("name") if isinstance(feature, dict) else feature
        if not isinstance(name, str):
            continue
        value = row.get("feature_state_value")
        if value is None:
            out[name] = bool(row.get("enabled"))
        elif isinstance(value, str) and value.lstrip("-").isdigit():
            out[name] = int(value)
        else:
            out[name] = value
    return out
