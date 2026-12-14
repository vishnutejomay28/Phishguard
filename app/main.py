from urllib.parse import urlparse
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator
from app.url_features import (
    get_url_length,
    get_subdomain_count,
    get_special_char_count,
    is_ip_address,
    has_suspicious_tld,
    detect_brand_similarity
)
from app.domain_features import get_domain_age


app = FastAPI(title="PhisGuard Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class URLRequest(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("URL cannot be empty")

        parsed = urlparse(value)

        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Please enter a valid HTTP or HTTPS URL")

        return value

        
@app.get("/")
def home():
    return {
        "message": "PhisGuard Backend is running!"
    }

@app.post("/analyze")
def analyze_url(data: URLRequest):

    url_length = get_url_length(data.url)
    subdomain_count = get_subdomain_count(data.url)
    special_char_count = get_special_char_count(data.url)
    ip_detected = is_ip_address(data.url)
    suspicious_tld = has_suspicious_tld(data.url)
    brand_result = detect_brand_similarity(data.url)
    domain_age = get_domain_age(data.url)

    return {
        "message": "Analysis completed",
        "url": data.url,
        "features": {
            "url_length": url_length,
            "subdomain_count": subdomain_count,
            "special_char_count": special_char_count,
            "ip_address_detected": ip_detected,
            "suspicious_tld": suspicious_tld,
            "brand_similarity": brand_result,
            "domain_age": domain_age
        }
    }