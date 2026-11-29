"""Vercel serverless entrypoint for the FlytBase Drone Security dashboard."""

import os
import sys
from urllib.parse import parse_qs, urlencode, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from dashboard import DashboardHandler, build_agent  # noqa: E402

# In-memory SQLite keeps the serverless function stateless on read-only filesystems.
_AGENT = build_agent(":memory:")


class handler(DashboardHandler):
    agent = _AGENT

    def do_GET(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query, keep_blank_values=True)
        route = qs.pop("__route", [None])[0]
        if route:
            clean_q = urlencode(qs, doseq=True)
            self.path = f"{route}?{clean_q}" if clean_q else route
        elif parsed.path == "/api/index":
            self.path = "/"
        return super().do_GET()
