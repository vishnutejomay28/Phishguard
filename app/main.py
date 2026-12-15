from pathlib import Path
from urllib.parse import urlsplit

import idna
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from app import url_features as urls
from app.network_features import network_features
from app.scoring import score

app = FastAPI(title="PhishGuard Backend")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"chrome-extension://[a-p]{32}",
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)


class URLRequest(BaseModel):
    url: str = Field(max_length=4096)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        value = value.strip()
        if any(c.isspace() or ord(c) < 32 or c == "\\" for c in value):
            raise ValueError("Invalid URL characters")
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.port == 0:
            raise ValueError("Please enter a valid HTTP or HTTPS URL")
        if "%" in parsed.hostname:
            raise ValueError("Invalid hostname")
        if not urls.is_ip_address(value):
            host = idna.encode(urls.hostname(value), uts46=True).decode()
            if "." not in host or host.endswith((".local", ".localhost", ".internal")):
                raise ValueError("Expected a public hostname")
        return value


@app.get("/")
def home():
    return {"message": "PhishGuard Backend is running!"}


@app.get("/demo", include_in_schema=False)
def demo_page():
    return FileResponse(Path(__file__).with_name("demo.html"))


@app.post("/analyze")
async def analyze_url(data: URLRequest):
    url = data.url
    parsed = urlsplit(url)
    literal = urls.is_ip_address(url)
    host = urls.hostname(url)
    if not literal:
        host = idna.encode(host, uts46=True).decode()
    features = {
        "url_length": urls.get_url_length(url),
        "subdomain_count": urls.get_subdomain_count(url),
        "special_char_count": urls.get_special_char_count(url),
        "ip_address_detected": literal,
        "has_userinfo": parsed.username is not None,
        "suspicious_tld": urls.has_suspicious_tld(url),
        "brand_similarity": urls.detect_brand_similarity(url),
        **await network_features(parsed, host, literal),
    }
    return {"message": "Analysis completed", "url": url, "features": features,
            **score(features)}
