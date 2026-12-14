def score(features):
    reasons = []

    def add(condition, points, reason):
        if condition:
            reasons.append(dict(reason=reason, points=points))

    age, dns, tls = (features[key] for key in ("domain_age", "dns", "tls"))
    brand = features["brand_similarity"]
    brand_weight = 60 if brand["similarity"] == 1 else 35
    add(brand["detected"], brand_weight, f"Possible {brand['brand']} impersonation")
    add(features["ip_address_detected"], 20, "IP address instead of domain")
    add(features["has_userinfo"], 30, "URL contains user information")
    add(features["suspicious_tld"], 10, "Watchlisted suffix")
    add(features["subdomain_count"] >= 3, 5, "Deep subdomain chain")
    add(features["url_length"] > 100, 5, "Long URL")
    add(features["special_char_count"] >= 8, 5, "Many special characters")
    if age["available"]:
        days = age["domain_age_days"]
        if days < 30:
            add(True, 30, "Registered less than 30 days ago")
        elif days < 180:
            add(True, 10, "Registered less than 180 days ago")
    add(tls.get("error") == "http", 10, "Unencrypted HTTP")
    add(tls.get("valid") is False, 30, "Certificate verification failed")

    total = min(100, sum(item["points"] for item in reasons))
    partial = (not age["available"] or not dns["available"]
               or (not tls["available"] and tls.get("error") != "http"))
    level = "high" if total >= 60 else "medium" if total >= 30 else "low"
    if partial and level == "low":
        level = "unknown"
    return dict(risk_score=total, risk_level=level, reasons=reasons, partial=partial)
