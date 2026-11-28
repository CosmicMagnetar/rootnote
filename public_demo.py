"""Serve the bundled synthetic checkout demo without shared state or credentials."""
import os
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

from adapter import analyze_scenario
from engine import DEFAULT_FLAGS, complete_investigation, record
from server import Handler, ROOT


class DemoHandler(Handler):
    def auth_ok(self):
        return True

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/health":
            return self.sendjson({"ok": True, "live_configured": False, "public_demo": True})
        if path == "/api/external-proof":
            return self.sendjson(self.external_report)
        if path not in {
            "/", "/index.html", "/style.css", "/app.js", "/api/investigate",
            "/api/snapshot", "/api/proof", "/api/baseline", "/api/regression-test",
        }:
            return self.sendjson({"error": "Unavailable in the public demo."}, 404)
        return super().do_GET()

    def do_POST(self):
        if not self.guard("POST"):
            return
        if urlsplit(self.path).path != "/api/capture-demo":
            return self.sendjson({"error": "Public demo uses a fixed synthetic fixture."}, 403)
        snapshot = record(DEFAULT_FLAGS)
        return self.sendjson({"snapshot": snapshot, "analysis": complete_investigation(snapshot)})


if __name__ == "__main__":
    DemoHandler.external_report = analyze_scenario(ROOT / "adapters" / "checkout.json")
    DemoHandler.external_report.pop("scenario_file", None)
    port = int(os.getenv("PORT", "8767"))
    ThreadingHTTPServer(("127.0.0.1", port), DemoHandler).serve_forever()
