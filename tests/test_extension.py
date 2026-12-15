"""Drive the Chrome scripts with actual ASGI responses and simulated Chrome APIs."""
import asyncio
import json
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from app.main import app
from demo import post, sample

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "https://sample.invalid/": (0, "unknown"),
    "http://127.0.0.1:8000/demo": (30, "medium"),
    "https://paypal-login.example.invalid/": (60, "high"),
}


async def preflight(origin):
    events = []

    async def send(event):
        events.append(event)

    await app({"type": "http", "method": "OPTIONS", "path": "/analyze",
               "query_string": b"", "headers": [
                   (b"origin", origin), (b"access-control-request-method", b"POST"),
                   (b"access-control-request-headers", b"content-type")]}, None, send)
    return events[0]


class ExtensionTests(unittest.TestCase):
    def test_cors(self):
        origin = b"chrome-extension://" + b"a" * 32
        allowed = asyncio.run(preflight(origin))
        self.assertEqual(allowed["status"], 200)
        self.assertEqual(dict(allowed["headers"])[b"access-control-allow-origin"], origin)
        for other in (b"https://example.com", origin + b".example.com", b"null"):
            denied = asyncio.run(preflight(other))
            self.assertEqual(denied["status"], 400)
            self.assertNotIn(b"access-control-allow-origin", dict(denied["headers"]))

    @patch("app.network_features.run_check")
    def test_demo_no_network(self, check):
        html = (ROOT / "app/demo.html").read_text(encoding="utf8")
        for url, expected in CASES.items():
            self.assertIn('href="' + url + '"', html)
            status, result = asyncio.run(post(url))
            self.assertEqual(status, 200)
            self.assertEqual((result["risk_score"], result["risk_level"]), expected)
            self.assertTrue(result["partial"])
        check.assert_not_called()

    @unittest.skipUnless(shutil.which("node"), "Install Node.js 20+ for extension tests")
    def test_worker_hover_and_popup(self):
        fixtures = {url: asyncio.run(post(url))[1] for url in CASES}
        url = "https://example.com/"
        fixtures[url] = asyncio.run(sample(url, 500))
        subprocess.run(["node", "tests/extension.cjs"], cwd=ROOT, check=True,
                       input=json.dumps(fixtures), text=True, timeout=20)
