"""Notification service smoke test. One flag (push_v2) breaks delivery; the others are bystanders."""
import json, os
f = json.loads(os.environ["ROOTNOTE_FLAGS_JSON"])
bad = f["push_v2"]
print(json.dumps({"ok": not bad, "code": "NOTIFY-500" if bad else "NOTIFY-200",
                  "message": "Push provider rejected the v2 payload" if bad else "Delivered"}))
