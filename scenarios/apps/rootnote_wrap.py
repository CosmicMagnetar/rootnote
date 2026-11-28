"""Turn ANY command into a Rootnote test: exit code 0 = pass, anything else = fail.

Usage in a scenario:  "command": ["python3", "scenarios/apps/rootnote_wrap.py", "--", "pytest", "-x", "tests/test_checkout.py"]
Your test reads the flag values from ROOTNOTE_FLAGS_JSON (all flags as JSON) or from
ROOTNOTE_FLAG_<NAME> (one variable per flag, name upper-cased).
"""
import json, subprocess, sys
argv = sys.argv[1:]
if argv[:1] == ["--"]:
    argv = argv[1:]
if not argv:
    print(json.dumps({"ok": False, "code": "NO_COMMAND", "message": "Usage: rootnote_wrap.py -- <command> [args]"}))
    sys.exit(0)
try:
    p = subprocess.run(argv, capture_output=True, text=True, timeout=25)
except Exception as exc:
    print(json.dumps({"ok": False, "code": "WRAP_ERROR", "message": str(exc)[:200]}))
    sys.exit(0)
tail = (p.stdout + p.stderr).strip().splitlines()[-1:] or [""]
print(json.dumps({"ok": p.returncode == 0, "code": "EXIT_%d" % p.returncode, "message": tail[0][:200]}))
