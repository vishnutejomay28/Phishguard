
import json
import urllib.request
from urllib.parse import urlparse
from datetime import datetime, timezone

def get_domain_age(url):

    # Extract domain name
    if "://" not in url:
        url = "//" + url

    hostname = urlparse(url).hostname

    if hostname:
        hostname = hostname.lower()

        if hostname.startswith("www."):
            hostname = hostname[4:]

    if not hostname:
        return {
            "available": False,
            "domain_age_days": None,
            "is_new_domain": None
        }

    # Query RDAP for registration information
    rdap_url = f"https://rdap.org/domain/{hostname}"

    try:
        request = urllib.request.Request(
            rdap_url,
            headers={"User-Agent": "PhisGuard/1.0"}
        )

        with urllib.request.urlopen(
            request, timeout=8
        ) as response:
            data = json.loads(response.read().decode())

        # Find registration date
        registration_date = None

        for event in data.get("events", []):
            if event.get("eventAction") == "registration":
                registration_date = event.get("eventDate")
                break

        if not registration_date:
            return {
                "available": False,
                "domain_age_days": None,
                "is_new_domain": None
            }

        # Calculate domain age
        created = datetime.fromisoformat(
            registration_date.replace("Z", "+00:00")
        )

        age = datetime.now(timezone.utc) - created
        age_days = age.days

        return {
            "available": True,
            "creation_date": registration_date,
            "domain_age_days": age_days,
            "is_new_domain": age_days < 180
        }

    except Exception:
        return {
            "available": False,
            "domain_age_days": None,
            "is_new_domain": None
        }