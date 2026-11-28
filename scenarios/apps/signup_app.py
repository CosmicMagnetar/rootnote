"""Signup flow smoke test. Two independent causes: (new_onboarding + hard verification) OR (bot_shield + strict_limits)."""
import json, os
f = json.loads(os.environ["ROOTNOTE_FLAGS_JSON"])
a = f["new_onboarding"] and f["email_verification"] == "hard"
b = f["bot_shield"] and f["rate_limit"] == 5
bad = a or b
print(json.dumps({"ok": not bad, "code": "SIGNUP-429" if bad else "SIGNUP-201",
                  "message": "Signup blocked for legitimate users" if bad else "Account created"}))
