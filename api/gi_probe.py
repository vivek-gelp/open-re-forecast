"""Probe: can a Vercel function in Mumbai (bom1) reach Grid-India? Allowlisted hosts only."""
import json
import urllib.request
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

ALLOW = {"grid-india.in", "webcdn.grid-india.in", "report.grid-india.in", "webapi.grid-india.in"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        url = parse_qs(urlparse(self.path).query).get("url", ["https://grid-india.in/en/reports/daily-psp-report"])[0]
        host = urlparse(url).hostname or ""
        out = {"url": url}
        if host not in ALLOW:
            out["error"] = "host not allowed"
        else:
            try:
                r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25)
                body = r.read(3_000_000)
                out.update(status=r.status, ctype=r.headers.get("content-type"), bytes=len(body), head=body[:3000].decode("latin-1"))
                pat = parse_qs(urlparse(self.path).query).get("grep", [None])[0]
                if pat:
                    import re as _re
                    out["grep"] = [body[max(0, m.start() - 400): m.end() + 600].decode("latin-1")
                                   for m in _re.finditer(pat.encode(), body)][:6]
                    out.pop("head", None)
                if b".xls" in body:
                    import re
                    out["xls_links"] = sorted(set(re.findall(rb"[\w/:.\-]+\.xlsx?", body)))[:20]
                    out["xls_links"] = [x.decode() for x in out["xls_links"]]
            except Exception as exc:  # noqa: BLE001
                out["error"] = repr(exc)[:300]
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)
