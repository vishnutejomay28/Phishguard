import ipaddress
from difflib import SequenceMatcher
from urllib.parse import urlparse


def get_url_length(url):
    return len(url)


def get_subdomain_count(url):
    parsed_url = urlparse(url)
    hostname = parsed_url.hostname

    if hostname is None:
        return 0

    try:
        ipaddress.ip_address(hostname)
        return 0
    except ValueError:
        pass

    parts = hostname.split(".")
    return max(0, len(parts) - 2)


def get_special_char_count(url):
    special_chars = ['@', '-', '_', '?', '=', '&', '%']

    count = 0

    for char in url:
        if char in special_chars:
            count += 1

    return count



def is_ip_address(url):
    hostname = urlparse(url).hostname

    if hostname is None:
        return False

    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False




SUSPICIOUS_TLDS = {
    ".xyz",
    ".top",
    ".click",
    ".tk",
    ".ml",
    ".ga",
    ".cf"
}


def has_suspicious_tld(url):
    if "://" not in url:
        url = "//" + url

    hostname = urlparse(url).hostname

    if not hostname:
        return False

    tld = "." + hostname.split(".")[-1].lower()

    return tld in SUSPICIOUS_TLDS



KNOWN_BRANDS = [
    "google",
    "amazon",
    "paypal",
    "microsoft",
    "apple",
    "facebook",
    "instagram"
]


def detect_brand_similarity(url):

    if "://" not in url:
        url = "//" + url

    hostname = urlparse(url).hostname

    if not hostname:
        return {
            "detected": False,
            "brand": None,
            "similarity": 0
        }

    domain_name = hostname.split(".")[0].lower()

    if domain_name in KNOWN_BRANDS:
        return {
            "detected": False,
            "brand": None,
            "similarity": 0
        }

    # Normalize commonly substituted characters
    normalized = domain_name.translate(
        str.maketrans({
            "0": "o",
            "1": "l",
            "3": "e",
            "5": "s",
            "8": "b"
        })
    )

    best_match = None
    best_score = 0

    for brand in KNOWN_BRANDS:

        score = SequenceMatcher(
            None, normalized, brand
        ).ratio()

        if score > best_score:
            best_score = score
            best_match = brand

    detected = best_score >= 0.80

    return {
        "detected": detected,
        "brand": best_match if detected else None,
        "similarity": round(best_score, 2)
    }

