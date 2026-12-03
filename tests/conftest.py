import gzip
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from streamlit_datacircle import client

PLAN = {"provider": "GetProspect", "api": "Employee email", "plan": "Growth 50k", "score": 84, "perThousand": 7.98,
        "page": "https://datacircle.dev/find-email-apis/getprospect/growth", "rank": 1}
CHEAP = {"provider": "WizLeads", "api": "Employee email", "plan": "Cartel", "score": None, "perThousand": 0.0172,
         "page": "https://datacircle.dev/find-email-apis/wizleads/cartel", "rank": None}
APIS = [{"api": "Employee email", "slug": "email-finder", "plans": 2, "providers": 2,
         "sheetPage": "https://datacircle.dev/email-finder-api-pricing",
         "bestPage": "https://datacircle.dev/best-email-finder-api",
         "best": {"provider": "GetProspect", "plan": "Growth 50k", "score": 84, "perThousand": 7.98}},
        {"api": "Employee profile", "slug": "linkedin-profile", "plans": 1, "providers": 1,
         "sheetPage": "https://datacircle.dev/linkedin-profile-api-pricing", "bestPage": None, "best": None}]
BEST = {"api": "Employee email", "slug": "email-finder", "sheetPage": "https://datacircle.dev/email-finder-api-pricing",
        "bestPage": "https://datacircle.dev/best-email-finder-api", "total": 5503, "plans": [PLAN, CHEAP]}
FOUND = {"total": 326, "offset": 0, "sheetPage": None, "bestPage": None, "plans": [PLAN]}
PROVIDER = {"provider": "Bright Data", "slug": "bright-data", "website": "https://brightdata.com",
            "apis": [{"api": "Employee profile", "slug": "linkedin-profile", "rank": 88,
                      "sheetPage": "https://datacircle.dev/linkedin-profile-api-pricing",
                      "bestPage": "https://datacircle.dev/best-linkedin-profile-api", "planCount": 4,
                      "plans": [{"provider": "Bright Data", "api": "Employee profile", "plan": "Pay as you go",
                                 "score": 41.2, "perThousand": 1.5, "rank": 12,
                                 "page": "https://datacircle.dev/linkedin-profile-apis/bright-data/pay-as-you-go"}]},
                     {"api": "Website contacts", "slug": "website-contacts", "rank": None,
                      "sheetPage": "https://datacircle.dev/website-contacts-api-pricing", "bestPage": None,
                      "planCount": 1, "plans": []}]}
UNKNOWN = {"error": "no API has the slug bright-data", "slugs": ["email-finder", "linkedin-profile"]}


class StandIn:
    """The API's four paths, as its spec gives them, on 127.0.0.1: each request kept, and the next answers of a path
    set by a test as (status, body, headers)."""

    def __init__(self):
        self.requests = []
        self.next = {}
        stand_in = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlsplit(self.path)
                stand_in.requests.append({"path": url.path, "query": parse_qs(url.query), "headers": dict(self.headers)})
                queued = stand_in.next.get(url.path)
                if queued:
                    status, body, headers = queued.pop(0)
                else:
                    status, body, headers = stand_in.answer(url.path)
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                for name, value in headers.items():
                    self.send_header(name, value)
                if "gzip" in self.headers.get("Accept-Encoding", ""):
                    raw = gzip.compress(raw)
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def answer(self, path):
        if path == "/v1/apis":
            return 200, APIS, {}
        if path == "/v1/apis/email-finder/best":
            return 200, BEST, {}
        if path.startswith("/v1/apis/") and path.endswith("/best"):
            return 404, dict(UNKNOWN, error=f"no API has the slug {path.split('/')[3]}"), {}
        if path == "/v1/plans":
            return 200, FOUND, {}
        if path == "/v1/providers/bright-data":
            return 200, PROVIDER, {}
        return 404, {"error": "no provider has this slug"}, {}

    def calls(self, path):
        return [request for request in self.requests if request["path"] == "/v1" + path]


@pytest.fixture
def stand_in(monkeypatch):
    server = StandIn()
    monkeypatch.setattr(client, "BASE_URL", server.url)
    client.clear_cache()
    yield server
    client.clear_cache()
    server.server.shutdown()
    server.server.server_close()
