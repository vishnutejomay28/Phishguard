"""Offline demo. No requests are sent to the sample sites."""
import asyncio
import json
from unittest.mock import patch

from app.main import app

# Historical hosts reported by Netcraft, including sites with trusted certificates.
# https://www.netcraft.com/blog/certificate-authorities-issue-hundreds-of-deceptive-ssl-certificates-to-fraudsters
CASES = [
    ("safe", "https://www.google.com/", 9000),
    ("safe", "https://accounts.google.com/signin", 9000),
    ("safe", "https://www.paypal.com/", 8000),
    ("safe", "https://docs.python.org/3/", 9000),
    ("new", "https://fresh-shop.example.com/", 8),
    ("phishing", "https://www.pay-pal.co.com/", 800),
    ("phishing", "https://emergencypaypal.net/", 800),
    ("phishing", "https://phypal.com/", 800),
]


async def post(url):
    body = json.dumps({"url": url}).encode()
    messages = []

    async def receive():
        return {"type": "http.request", "body": body}

    async def send(message):
        messages.append(message)

    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
               "method": "POST", "scheme": "http", "path": "/analyze",
               "query_string": b"", "headers": [(b"content-type", b"application/json")]},
              receive, send)
    return messages[0]["status"], json.loads(messages[1]["body"])


async def sample(url, days):
    with (
        patch("app.network_features.get_domain_age", return_value=dict(
            available=True, domain_age_days=days, is_new_domain=days < 180)),
        patch("app.network_features.resolve", return_value=dict(
            available=True, addresses=["93.184.216.34"], has_ipv6=False)),
        patch("app.network_features.inspect_tls", return_value=dict(
            available=True, valid=True, version="TLSv1.3")),
    ):
        status, result = await post(url)
        assert status == 200, result
        return result


async def demo():
    print("OFFLINE | Synthetic DNS, certificate and registration data")
    for category, url, days in CASES:
        result = await sample(url, days)
        print(category, url.replace(".", "[.]"), result["risk_score"],
              result["risk_level"], [r["reason"] for r in result["reasons"]])


if __name__ == "__main__":
    asyncio.run(demo())
