// Phishing Detector — Manifest V3 background service worker.
// Handles page navigation, hovered-link requests, local caching and popup messages.

const CACHE_DURATION = 10 * 60 * 1000;
const BACKEND_URL = "http://localhost:8000/analyze";
const LATEST_RESULT_KEY = "latestAnalysis";

function getCacheKey(url) {
    return "url_" + encodeURIComponent(url);
}

async function saveCachedResult(url, result) {
    const cacheData = {
        result: result,
        expiry: Date.now() + CACHE_DURATION
    };

    await chrome.storage.local.set({
        [getCacheKey(url)]: cacheData
    });
}

async function getCachedResult(url) {
    const key = getCacheKey(url);
    const data = await chrome.storage.local.get(key);
    const cached = data[key];

    if (!cached) {
        return null;
    }

    if (Date.now() >= cached.expiry) {
        await chrome.storage.local.remove(key);
        return null;
    }

    return cached.result;
}

// Prevent simultaneous requests for the same uncached URL.
const inFlightRequests = new Map();

async function analyzeURL(url) {
    const cached = await getCachedResult(url);

    if (cached !== null) {
        console.log("Cache Hit:", url);
        return cached;
    }

    if (inFlightRequests.has(url)) {
        return inFlightRequests.get(url);
    }

    const requestPromise = (async () => {
        console.log("Cache Miss. Calling FastAPI:", url);

        const response = await fetch(BACKEND_URL, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ url: url })
        });

        if (!response.ok) {
            throw new Error(
                `FastAPI request failed: ${response.status} ${response.statusText}`
            );
        }

        const result = await response.json();
        await saveCachedResult(url, result);
        return result;
    })();

    inFlightRequests.set(url, requestPromise);

    try {
        return await requestPromise;
    } finally {
        inFlightRequests.delete(url);
    }
}

async function saveLatestResult(url, result) {
    await chrome.storage.local.set({
        [LATEST_RESULT_KEY]: {
            url: url,
            result: result,
            checkedAt: Date.now()
        }
    });
}

function isWebURL(url) {
    return typeof url === "string" &&
        (url.startsWith("http://") || url.startsWith("https://"));
}

async function handleNavigation(details) {
    if (details.frameId !== 0 || !isWebURL(details.url)) {
        return;
    }

    const url = details.url;
    console.log("Navigation detected:", url);

    try {
        const result = await analyzeURL(url);
        await saveLatestResult(url, result);
        console.log("Navigation analysis complete:", result);
    } catch (error) {
        console.error("Navigation analysis failed:", url, error);
        await chrome.storage.local.set({
            [LATEST_RESULT_KEY]: {
                url: url,
                error: error.message,
                checkedAt: Date.now()
            }
        });
    }
}

// Register listeners at top level so Chrome can restore them when the
// Manifest V3 service worker wakes up.
chrome.webNavigation.onCommitted.addListener(handleNavigation);

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (!message || typeof message.type !== "string") {
        return;
    }

    if (message.type === "ANALYZE_URL") {
        const url = message.url;

        if (!isWebURL(url)) {
            sendResponse({ ok: false, error: "Only HTTP and HTTPS URLs can be analyzed." });
            return;
        }

        analyzeURL(url)
            .then(async result => {
                await saveLatestResult(url, result);
                sendResponse({ ok: true, url: url, result: result });
            })
            .catch(error => {
                sendResponse({ ok: false, url: url, error: error.message });
            });

        return true; // Keep the message channel open for the async response.
    }

    if (message.type === "GET_ANALYSIS") {
        const url = message.url;

        if (!isWebURL(url)) {
            sendResponse({ ok: false, error: "This page cannot be analyzed." });
            return;
        }

        getCachedResult(url)
            .then(result => {
                sendResponse({ ok: true, url: url, result: result });
            })
            .catch(error => {
                sendResponse({ ok: false, error: error.message });
            });

        return true;
    }
});

console.log("Phishing Detector service worker loaded.");
