import json
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit

import tldextract

# Use the packaged Public Suffix List. No first-request network fetch.
extract = tldextract.TLDExtract(cache_dir=None, suffix_list_urls=())


def age_unavailable(reason):
    return dict(available=False, domain_age_days=None, is_new_domain=None, error=reason)


def get_domain_age(url):
    host = urlsplit(url if "://" in url else "//" + url).hostname
    domain = extract(host or "").top_domain_under_public_suffix
    if not domain:
        return age_unavailable("no_registered_domain")

    request = urllib.request.Request(
        f"https://rdap.org/domain/{domain}", headers={"User-Agent": "PhishGuard/1.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            data = json.loads(response.read(1_048_576))
        for event in data.get("events", []):
            if event.get("eventAction") != "registration":
                continue
            date = event["eventDate"]
            created = datetime.fromisoformat(date.replace("Z", "+00:00"))
            days = (datetime.now(timezone.utc) - created).days
            if days < 0:
                return age_unavailable("invalid_date")
            return dict(available=True, domain=domain, creation_date=date,
                        domain_age_days=days, is_new_domain=days < 180)
        return age_unavailable("missing_registration")
    except TimeoutError:
        return age_unavailable("timeout")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return age_unavailable("rdap_unavailable")
