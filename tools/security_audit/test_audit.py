"""Local-only checks of the audit runner's bounded live probes."""

import json
import tempfile
import threading
import unittest
from argparse import Namespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from audit import Audit


class ProbeHandler(BaseHTTPRequestHandler):
    requests = []

    def log_message(self, *_args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.requests.append((self.path, length))
        self.send_response(413 if length > 200 * 1024 else 401)
        self.end_headers()

    def do_PUT(self):
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        self.requests.append((self.path, length))
        count = sum(1 for path, size in self.requests if path == "/flags/" and size == 2)
        self.send_response(413 if length > 10 * 1024 else 429 if count == 4 else 400)
        self.end_headers()


class AuditProbeTests(unittest.TestCase):
    def test_bounded_probes_and_redacted_evidence(self):
        ProbeHandler.requests = []
        server = ThreadingHTTPServer(("127.0.0.1", 0), ProbeHandler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                base = f"http://127.0.0.1:{server.server_port}"
                audit = Audit(Namespace(output=Path(tmp), website=base, forcad=base))
                audit.http_probes()
                self.assertEqual(len(ProbeHandler.requests), 7)
                self.assertEqual([r["status"] for r in audit.results], ["PASS"] * 4)
                self.assertEqual(ProbeHandler.requests[-1][1], 11 * 1024)
                self.assertEqual(audit.save(), 0)
                report = (audit.run_dir / "results.json").read_text()
                self.assertNotIn("audit-invalid-", report)
                self.assertEqual(len(json.loads(report)["results"]), 4)
                self.assertEqual(len((audit.run_dir / "results.sha256").read_text().splitlines()), 2)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
