// Manifest V3 service worker. Only the worker talks to the local API.
const BACKEND_URL = "http://127.0.0.1:8000/analyze";
const inFlight = new Map();
const cache = chrome.storage.session;
const prefix = "scan:";

function webURL(value) {
    if (typeof value !== "string") return null;
    try {
        const url = new URL(value);
        if (!["http:", "https:"].includes(url.protocol)) return null;
        url.hash = "";
        // Keep the userinfo signal without sending credentials.
        if (url.username || url.password) {
            url.username = "user";
            url.password = "";
        }
        return url.href;
    } catch {
        return null;
    }
}

async function cacheKey(url) {
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(url));
    return prefix + Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("");
}

async function saveResult(key, result) {
    // Never store the echoed URL, query string or credentials.
    const now = Date.now();
    const entries = Object.entries(await cache.get(null))
        .filter(([k]) => k.startsWith(prefix) && k !== key)
        .sort((a, b) => b[1].expires - a[1].expires);
    const expired = entries.filter(([, v], i) => i >= 99 || v.expires <= now);
    if (expired.length) await cache.remove(expired.map(([k]) => k));
    await cache.set({ [key]: { result, expires: now + (result.partial ? 30000 : 600000) } });
}

async function requestScan(url, force) {
    const key = await cacheKey(url);
    if (!force) {
        const hit = (await cache.get(key))[key];
        if (hit?.expires > Date.now()) return { result: hit.result, cached: true };
    }
    await cache.remove(key);
    let response;
    try {
        response = await fetch(BACKEND_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url }),
            signal: AbortSignal.timeout(7000),
            credentials: "omit",
            redirect: "error"
        });
    } catch (error) {
        throw new Error(error.name === "TimeoutError" ? "Scan timed out. Try again."
            : "Cannot reach FastAPI. Run start.cmd and try again.");
    }
    if (response.status === 422) throw new Error("This URL is unsupported by PhishGuard.");
    if (!response.ok) throw new Error("Scan failed (HTTP " + response.status + ").");
    const { risk_level, risk_score, reasons, partial, features } = await response.json();
    if (!["low", "medium", "high", "unknown"].includes(risk_level) ||
        !Number.isInteger(risk_score) || risk_score < 0 || risk_score > 100 ||
        typeof partial !== "boolean" || !features?.dns || !features.tls || !features.domain_age ||
        !Array.isArray(reasons) || !reasons.every(r => typeof r?.reason === "string" && Number.isFinite(r.points))) {
        throw new Error("Unexpected response. Check which backend is running on port 8000.");
    }
    const result = { risk_level, risk_score, reasons, partial, features };
    await saveResult(key, result).catch(() => {}); // A full cache must not hide a valid scan.
    return { result, cached: false };
}

function analyzeURL(url, force = false) {
    if (!inFlight.has(url)) {
        inFlight.set(url, requestScan(url, force).finally(() => inFlight.delete(url)));
    }
    return inFlight.get(url);
}

function handleNavigation(details) {
    const url = webURL(details.url);
    if (details.frameId === 0 && url) {
        // Open popups retry failed scans. Do not log browsing history.
        return analyzeURL(url).catch(() => {});
    }
}

chrome.webNavigation.onCommitted.addListener(handleNavigation);
chrome.webNavigation.onHistoryStateUpdated.addListener(handleNavigation);

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (!["GET_ANALYSIS", "ANALYZE_URL", "LINK_HOVER"].includes(message?.type)) return;
    const url = webURL(message.url);
    if (!url) {
        sendResponse({ ok: false, error: "Open an HTTP or HTTPS page to scan it." });
        return;
    }
    analyzeURL(url, message.type === "ANALYZE_URL")
        .then(data => sendResponse({ ok: true, ...data }))
        .catch(error => sendResponse({ ok: false, error: error.message }));
    return true;
});
