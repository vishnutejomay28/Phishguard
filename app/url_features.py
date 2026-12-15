from difflib import SequenceMatcher
from ipaddress import ip_address
from urllib.parse import urlsplit

from app.domain_features import extract

SUSPICIOUS_TLDS = {"xyz", "top", "click", "tk", "ml", "ga", "cf"}
KNOWN_BRANDS = ("google", "amazon", "paypal", "microsoft", "apple", "facebook", "instagram")
SUBSTITUTIONS = str.maketrans("01358", "olesb")


def hostname(url):
    return (urlsplit(url if "://" in url else "//" + url).hostname or "").rstrip(".")


def get_url_length(url):
    return len(url)


def get_subdomain_count(url):
    subdomain = extract(hostname(url)).subdomain
    return len(subdomain.split(".")) if subdomain else 0


def get_special_char_count(url):
    return sum(char in "@-_?=&%" for char in url)


def is_ip_address(url):
    try:
        ip_address(hostname(url))
        return True
    except ValueError:
        return False


def has_suspicious_tld(url):
    return hostname(url).split(".")[-1] in SUSPICIOUS_TLDS


def detect_brand_similarity(url):
    parts = extract(hostname(url))
    if parts.domain in KNOWN_BRANDS:
        return dict(detected=False, brand=None, similarity=0)
    labels = [parts.domain, *parts.subdomain.split(".")]
    best, match = 0, None
    for label in labels:
        normalized = label.translate(SUBSTITUTIONS).replace("-", "")
        for brand in KNOWN_BRANDS:
            score = SequenceMatcher(None, normalized, brand).ratio()
            if brand in normalized and any(word in normalized for word in (
                "secure", "verify", "login", "account", "emergency", "support"
            )):
                score = 1.0
            if score > best:
                best, match = score, brand
    return dict(detected=best >= 0.8, brand=match if best >= 0.8 else None,
                similarity=round(best, 2))
