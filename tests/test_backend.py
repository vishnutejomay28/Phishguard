import asyncio
import json
import socket
import ssl
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import network_features as net
from app.domain_features import get_domain_age
from demo import CASES, post, sample


class IntegrationTests(unittest.TestCase):
    def test_calibration(self):
        for category, url, days in CASES:
            with self.subTest(url=url):
                result = asyncio.run(sample(url, days))
                self.assertFalse(result["partial"])
                if category == "phishing":
                    self.assertIn(result["risk_level"], ("medium", "high"))
                else:
                    self.assertEqual(result["risk_level"], "low" if category == "safe" else "medium")

    def test_other_urls(self):
        for url in ("https://pineapple.com", "https://www.amazon.co.uk",
                    "https://github.com/", "https://www.apple.com/"):
            self.assertEqual(asyncio.run(sample(url, 500))["risk_score"], 0, url)
        result = asyncio.run(sample("http://paypal.com@paypa1-login.xyz/", 3))
        self.assertEqual(result["risk_score"], 100)
        self.assertEqual(result["risk_level"], "high")

    def test_bad_input(self):
        for url in ("", "ftp://example.org", "https://a..b", "https://bad host.com",
                    "https://localhost", "https://example.com:99999", "http://[bad"):
            self.assertEqual(asyncio.run(post(url))[0], 422, url)

    @patch("app.network_features.inspect_tls")
    @patch("app.network_features.get_domain_age", side_effect=TimeoutError)
    @patch("socket.getaddrinfo")
    def test_non_public(self, lookup, age, tls):
        lookup.return_value = [(0, 0, 0, "", (ip, 443)) for ip in ("8.8.8.8", "127.0.0.1")]
        for url in ("https://example.com", "https://127.0.0.1", "https://[::1]"):
            status, result = asyncio.run(post(url))
            self.assertEqual(status, 200)
            self.assertEqual(result["features"]["tls"]["error"], "no_public_address")
        tls.assert_not_called()

    @patch("app.network_features.get_domain_age", side_effect=TimeoutError)
    @patch("socket.getaddrinfo", side_effect=socket.gaierror(socket.EAI_NONAME, "missing"))
    def test_missing_dns(self, lookup, age):
        status, result = asyncio.run(post("https://example.com"))
        self.assertEqual(status, 200)
        self.assertEqual(result["features"]["dns"]["error"], "not_found")
        self.assertEqual(result["risk_score"], 0)
        self.assertEqual(result["risk_level"], "unknown")

    @patch("app.network_features.TIMEOUT", 0.05)
    @patch("app.network_features.DNS_TIMEOUT", 0.03)
    @patch("app.network_features.resolve", side_effect=lambda host: time.sleep(.5))
    @patch("app.network_features.get_domain_age", side_effect=lambda host: time.sleep(.5))
    def test_deadline(self, age, dns):
        start = time.monotonic()
        status, result = asyncio.run(post("https://example.com"))
        self.assertLess(time.monotonic() - start, .4)
        self.assertEqual(status, 200)
        for key in ("dns", "domain_age"):
            self.assertEqual(result["features"][key]["error"], "timeout")
        self.assertEqual(result["risk_level"], "unknown")

    @patch("app.network_features.get_domain_age", side_effect=TimeoutError)
    @patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", ("8.8.8.8", 443))])
    @patch("socket.create_connection")
    @patch.object(net.TLS_CONTEXT, "wrap_socket")
    def test_certificate(self, wrap, connect, lookup, age):
        conn = wrap.return_value.__enter__.return_value
        conn.getpeercert.return_value = {"notAfter": "Aug 10 12:00:00 2035 GMT",
                                         "issuer": ((("organizationName", "Example CA"),),)}
        conn.version.return_value = "TLSv1.3"
        url = "https://www.example.com/path"
        result = asyncio.run(post(url))[1]
        self.assertEqual(result["features"]["tls"]["issuer"], "Example CA")
        self.assertEqual(connect.call_args.args[0], ("8.8.8.8", 443))
        self.assertEqual(wrap.call_args.kwargs["server_hostname"], "www.example.com")
        wrap.side_effect = ssl.SSLCertVerificationError()
        result = asyncio.run(post(url))[1]
        self.assertFalse(result["features"]["tls"]["valid"])
        self.assertEqual(result["risk_score"], 30)
        wrap.side_effect = TimeoutError
        result = asyncio.run(post(url))[1]
        self.assertEqual(result["features"]["tls"]["error"], "timeout")
        self.assertTrue(result["features"]["dns"]["available"])

    @patch("urllib.request.urlopen")
    def test_rdap(self, fetch):
        response = fetch.return_value.__enter__.return_value
        for days in (2, 179, 180, 600):
            date = datetime.now(timezone.utc) - timedelta(days=days)
            response.read.return_value = json.dumps({"events": [
                {"eventAction": "registration", "eventDate": date.isoformat()}]})
            result = get_domain_age("https://portal.example.co.uk/path")
            self.assertEqual(fetch.call_args.args[0].full_url, "https://rdap.org/domain/example.co.uk")
            self.assertEqual(result["domain_age_days"], days)
            self.assertEqual(result["is_new_domain"], days < 180)
        response.read.return_value = b"bad response"
        self.assertFalse(get_domain_age("example.com")["available"])

    @patch.object(net.SLOTS, "acquire", return_value=False)
    def test_busy(self, acquire):
        status, result = asyncio.run(post("https://example.com"))
        self.assertEqual(status, 200)
        self.assertTrue(result["partial"])
        self.assertEqual(result["features"]["dns"]["error"], "busy")
        self.assertEqual(result["features"]["domain_age"]["error"], "busy")

    @patch("app.network_features.inspect_tls")
    def test_http_and_custom_ports(self, tls):
        for url, reason in (("http://8.8.8.8", "http"),
                            ("https://8.8.8.8:8443", "unsupported_port")):
            result = asyncio.run(post(url))[1]
            self.assertEqual(result["features"]["tls"]["error"], reason)
        tls.assert_not_called()
