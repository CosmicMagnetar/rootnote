"""Smoke test for the two search handlers in the one-flag demo."""
import json
import os


def search(query, instant_search):
    catalog = ("Rootnote guide", "Flagsmith guide")
    if instant_search:
        return []  # The new handler serves an empty index.
    return [title for title in catalog if query.casefold() in title.casefold()]


flags = json.loads(os.environ["ROOTNOTE_FLAGS_JSON"])
results = search("rootnote", flags["instant_search"])
ok = results == ["Rootnote guide"]
print(json.dumps({
    "ok": ok,
    "code": "SEARCH-200" if ok else "SEARCH-EMPTY",
    "message": "Expected search result returned" if ok else "Search returned no results",
}))
