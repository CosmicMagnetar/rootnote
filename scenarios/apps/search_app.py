"""Search service smoke test. Stale results appear only when semantic ranking and the result cache are both on."""
import json, os
f = json.loads(os.environ["ROOTNOTE_FLAGS_JSON"])
stale = f["semantic_search"] and f["result_cache"]
print(json.dumps({"ok": not stale, "code": "SEARCH-STALE" if stale else "SEARCH-200",
                  "message": "Cache served embeddings from before the reindex" if stale else "Fresh results returned"}))
