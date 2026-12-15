import asyncio
import ipaddress
import logging
import socket
import ssl
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app.domain_features import age_unavailable, get_domain_age

# getaddrinfo can outlive a request. Keep outstanding work bounded even then.
POOL = ThreadPoolExecutor(max_workers=16)
SLOTS = threading.BoundedSemaphore(16)
TIMEOUT = 4.0
DNS_TIMEOUT = 2.0
TLS_CONTEXT = ssl.create_default_context()


async def run_check(function, argument, timeout):
    if timeout <= 0:
        return {"available": False, "error": "timeout"}
    if not SLOTS.acquire(blocking=False):
        return {"available": False, "error": "busy"}
    try:
        future = POOL.submit(function, argument)
    except RuntimeError:
        SLOTS.release()
        return {"available": False, "error": "busy"}
    future.add_done_callback(lambda _: SLOTS.release())
    try:
        return await asyncio.wait_for(asyncio.wrap_future(future), timeout)
    except TimeoutError:
        return {"available": False, "error": "timeout"}
    except OSError:
        return {"available": False, "error": "connection_failed"}
    except Exception:
        logging.exception("Analyzer failed: %s", function.__name__)
        return {"available": False, "error": "analyzer_failed"}


def public_address(address):
    ip = ipaddress.ip_address(address)
    return (ip.is_global and not ip.is_multicast and not ip.is_reserved
            and not getattr(ip, "ipv4_mapped", None)
            and not getattr(ip, "sixtofour", None)
            and not getattr(ip, "teredo", None))


def resolve(host):
    try:
        rows = socket.getaddrinfo(host + ".", 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        reason = "not_found" if exc.errno == socket.EAI_NONAME else "dns_unavailable"
        return dict(available=False, error=reason)
    addresses = list(dict.fromkeys(row[4][0] for row in rows))
    if not addresses or not all(map(public_address, addresses)):
        return dict(available=False, error="non_public_address")
    return dict(available=True, addresses=addresses,
                has_ipv6=any(":" in ip for ip in addresses))


def inspect_tls(target):
    host, address = target
    # Pin the validated numeric address while verifying the original hostname.
    try:
        with socket.create_connection((address, 443), timeout=2) as raw:
            with TLS_CONTEXT.wrap_socket(raw, server_hostname=host) as conn:
                cert = conn.getpeercert()
                expires = cert["notAfter"]
                return dict(available=True, valid=True, version=conn.version(),
                            expires=expires, days_remaining=int(
                                (ssl.cert_time_to_seconds(expires) - time.time()) // 86400),
                            issuer=dict(item for group in cert["issuer"]
                                        for item in group).get("organizationName"))
    except ssl.SSLCertVerificationError:
        return dict(available=True, valid=False, error="certificate_invalid")


async def network_features(parsed, host, literal):
    # Reserved examples must not trigger RDAP, DNS or TLS requests.
    if host.endswith((".invalid", ".test")):
        return dict(domain_age=age_unavailable("reserved_domain"),
                    dns=dict(available=False, error="reserved_domain"),
                    tls=dict(available=False, error="http" if parsed.scheme == "http"
                             else "reserved_domain"))

    async def age():
        if literal:
            return age_unavailable("ip_literal")
        result = await run_check(get_domain_age, "https://" + host, TIMEOUT)
        return result if result["available"] else age_unavailable(result["error"])

    async def transport():
        deadline = asyncio.get_running_loop().time() + TIMEOUT
        if literal:
            dns = dict(available=False, error="ip_literal")
            address = host if public_address(host) else None
        else:
            dns = await run_check(resolve, host, DNS_TIMEOUT)
            address = next(iter(dns.get("addresses", [])), None)
        if parsed.scheme != "https":
            tls = dict(available=False, error="http")
        elif parsed.port not in (None, 443):
            tls = dict(available=False, error="unsupported_port")
        elif not address:
            tls = dict(available=False, error="no_public_address")
        else:
            remaining = deadline - asyncio.get_running_loop().time()
            tls = await run_check(inspect_tls, (host, address), remaining)
        return dns, tls

    domain, (dns, tls) = await asyncio.gather(age(), transport())
    return dict(domain_age=domain, dns=dns, tls=tls)
