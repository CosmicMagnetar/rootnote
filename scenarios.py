"""Scenario registry: point Rootnote at any app by naming a test command and up to 8 flags.

A scenario is a JSON file in scenarios/. The command is run (no shell) once per flag
combination with the flag values in ROOTNOTE_FLAGS_JSON and ROOTNOTE_FLAG_<NAME>.
It must print one JSON object: {"ok": true|false, "code": "...", "message": "..."}.
"""
from __future__ import annotations
from pathlib import Path
import json, os, re, shlex, tempfile
import flagsmith_capture
from adapter import AdapterError, analyze_scenario, generate_regression, project_root, read_scenario, run_case

ROOT = Path(__file__).resolve().parent
DIR = Path(os.getenv('ROOTNOTE_SCENARIO_DIR') or ROOT / 'scenarios')
ID_RE = re.compile(r'^[a-z0-9][a-z0-9-]{1,39}$')


def _path(sid: str) -> Path:
    if not isinstance(sid, str) or not ID_RE.match(sid):
        raise AdapterError('Invalid scenario id')
    return DIR / f'{sid}.json'


def load(sid: str) -> dict:
    p = _path(sid)
    if not p.is_file():
        raise KeyError(sid)
    return read_scenario(p)


def _summary(sid: str, d: dict) -> dict:
    changed = [k for k in d['healthy'] if d['healthy'][k] != d['failing'][k]]
    return {'id': sid, 'name': d.get('name', sid), 'description': d.get('description', ''), 'builtin': bool(d.get('builtin')),
            'command': d['command'], 'flags': list(d['healthy']), 'healthy': d['healthy'], 'failing': d['failing'],
            'notes': d.get('flag_notes', {}), 'combinations': 2 ** len(changed), 'repeats': d.get('repeats', 3),
            'timeout_seconds': d.get('timeout_seconds', 5)}


def list_all() -> list[dict]:
    out = []
    DIR.mkdir(parents=True, exist_ok=True)
    for p in sorted(DIR.glob('*.json')):
        try:
            out.append(_summary(p.stem, read_scenario(p)))
        except (AdapterError, ValueError, KeyError):
            continue
    out.sort(key=lambda s: (not s['builtin'], s['name']))
    return out


def get(sid: str) -> dict:
    return _summary(sid, load(sid))


def _coerce(raw):
    if isinstance(raw, (bool, int, float)):
        return raw
    s = str(raw).strip()
    if s.lower() in ('true', 'on', 'yes'): return True
    if s.lower() in ('false', 'off', 'no'): return False
    if re.fullmatch(r'-?\d+', s): return int(s)
    return s


def _slug(name: str) -> str:
    s = re.sub(r'[^a-z0-9]+', '-', str(name).lower()).strip('-')[:36]
    return s if len(s) >= 2 else 'scenario-' + s


def save(payload: dict, *, allow_commands: bool) -> dict:
    """Create or update a user scenario from the form the UI sends."""
    if not allow_commands:
        raise AdapterError('Custom commands are disabled on this server (set ROOTNOTE_ALLOW_CUSTOM=1 to enable)')
    name = str(payload.get('name', '')).strip()
    if not name or len(name) > 80:
        raise AdapterError('Give the scenario a name (80 characters or fewer)')
    command = payload.get('command')
    if isinstance(command, str):
        try:
            command = shlex.split(command)
        except ValueError as exc:
            raise AdapterError('Could not read the command: ' + str(exc))
    flags = payload.get('flags')
    if not isinstance(flags, list) or not 1 <= len(flags) <= 8:
        raise AdapterError('Add between 1 and 8 flags')
    healthy, failing = {}, {}
    for f in flags:
        n = str(f.get('name', '')).strip()
        if not n or n in healthy:
            raise AdapterError('Every flag needs a unique name')
        healthy[n], failing[n] = _coerce(f.get('healthy')), _coerce(f.get('failing'))
        if type(healthy[n]) != type(failing[n]):
            raise AdapterError(f'{n}: healthy and failing values must be the same kind (both on/off, both numbers, or both text)')
    sid = payload.get('id') or _slug(name)
    path = _path(sid)
    if path.exists() and read_scenario(path).get('builtin'):
        raise AdapterError('Built-in scenarios cannot be overwritten')
    data = {'schema_version': 1, 'name': name, 'description': str(payload.get('description', ''))[:300], 'command': command,
            'healthy': healthy, 'failing': failing, 'timeout_seconds': payload.get('timeout_seconds', 5),
            'repeats': payload.get('repeats', 3), 'max_trials': 128}
    with tempfile.TemporaryDirectory() as td:       # validate before anything touches the real folder
        probe = Path(td) / 'probe.json'
        probe.write_text(json.dumps(data))
        read_scenario(probe)
    DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n')
    return get(sid)


def delete(sid: str) -> None:
    p = _path(sid)
    if not p.is_file():
        raise KeyError(sid)
    if read_scenario(p).get('builtin'):
        raise AdapterError('Built-in scenarios cannot be deleted')
    p.unlink()


def run_once(sid: str, flags: dict) -> dict:
    d = load(sid)
    if not isinstance(flags, dict) or set(flags) != set(d['healthy']):
        raise AdapterError('Send a value for every flag')
    for k, v in flags.items():
        if v not in (d['healthy'][k], d['failing'][k]) or type(v) != type(d['healthy'][k]):
            raise AdapterError(f'{k}: only the healthy value ({d["healthy"][k]!r}) or failing value ({d["failing"][k]!r}) can be tested')
    r = run_case(d, flags, cwd=project_root(_path(sid)))
    return {'flags': flags, 'ok': r['ok'], 'code': r['code'], 'valid': r['valid'], 'message': r['detail']}


def analyze(sid: str, identities: tuple[str, str] | None = None) -> dict:
    _path(sid)
    load(sid)
    return analyze_scenario(_path(sid), identities=identities)


def regression(sid: str) -> str:
    receipt = analyze(sid)
    return generate_regression(_path(sid), receipt)


# ---------- Auto-detection (the form still lets you edit everything) ----------
def detect_flagsmith(healthy_identity: str, failing_identity: str, *, limit: int = 8) -> dict:
    """Read both customers from Flagsmith and propose flags, putting the ones that differ first."""
    h = flagsmith_capture.capture_all(healthy_identity)
    f = flagsmith_capture.capture_all(failing_identity)
    names = [n for n in h if n in f and type(h[n]) == type(f[n])]
    differing = [n for n in names if h[n] != f[n]]
    same = [n for n in names if h[n] == f[n]]
    chosen = (differing + same)[:limit]
    return {'flags': [{'name': n, 'healthy': h[n], 'failing': f[n], 'differs': h[n] != f[n]} for n in chosen],
            'total_in_flagsmith': len(names), 'differ': len(differing),
            'note': (f'{len(differing)} of {len(names)} flags differ between the two customers.' +
                     (f' Showing the first {limit}.' if len(names) > limit else ''))}


_CODE_EXT = {'.py', '.js', '.jsx', '.ts', '.tsx', '.mjs', '.go', '.java', '.kt', '.rb', '.php', '.cs', '.swift', '.vue', '.svelte'}
_SKIP_DIRS = {'node_modules', '.git', 'venv', '.venv', '__pycache__', 'dist', 'build', '.next', 'vendor', 'target', '.tox'}
_PATTERNS = [
    re.compile(r'(?:is_feature_enabled|get_feature_value|get_flag|isFeatureEnabled|hasFeature|has_feature|getValue|get_value|isEnabled|is_enabled|feature_enabled|featureEnabled|isOn|flag_enabled|useFlags?)\s*\(\s*[\'"]([A-Za-z0-9_.\-]{2,60})[\'"]'),
    re.compile(r'flags?\[\s*[\'"]([A-Za-z0-9_.\-]{2,60})[\'"]\s*\]'),
    re.compile(r'ROOTNOTE_FLAG_([A-Z0-9_]{2,60})'),
]


def detect_code(path: str, *, allow: bool, limit: int = 8) -> dict:
    """Find feature-flag names used in a source folder. Returns names and where they appear, never file contents."""
    if not allow:
        raise AdapterError('Scanning folders is disabled on this server (set ROOTNOTE_ALLOW_CUSTOM=1)')
    root = Path(str(path)).expanduser()
    if not root.is_dir():
        raise AdapterError('That folder does not exist on the machine running Rootnote')
    found: dict[str, list[str]] = {}
    scanned = 0
    for dirpath, dirnames, files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS and not d.startswith('.')]
        for fn in files:
            if Path(fn).suffix not in _CODE_EXT:
                continue
            fp = Path(dirpath) / fn
            try:
                if fp.stat().st_size > 400_000:
                    continue
                text = fp.read_text(errors='ignore')
            except OSError:
                continue
            scanned += 1
            if scanned > 4000:
                break
            for i, line in enumerate(text.splitlines(), 1):
                for pat in _PATTERNS:
                    for m in pat.finditer(line):
                        name = m.group(1)
                        if pat is _PATTERNS[2]:
                            name = name.lower()
                        found.setdefault(name, []).append(f'{fp.relative_to(root)}:{i}')
        if scanned > 4000:
            break
    ranked = sorted(found.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    return {'scanned_files': scanned, 'found': len(ranked),
            'flags': [{'name': n, 'healthy': False, 'failing': True, 'seen': len(w), 'where': w[:3]} for n, w in ranked[:limit]],
            'note': 'Values are a starting guess (off for healthy, on for failing). Edit them, and remove flags that are not part of the problem.'}
