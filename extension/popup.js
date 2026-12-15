const siteUrl = document.getElementById("siteUrl");
const statusBadge = document.getElementById("statusBadge");
const scoreText = document.getElementById("scoreText");
const scoreBar = document.getElementById("scoreBar");
const statusText = document.getElementById("statusText");
const reasonsList = document.getElementById("reasonsList");
const message = document.getElementById("message");
const refreshButton = document.getElementById("refreshButton");

let currentURL = "";

function sendMessage(data) {
    return new Promise((resolve, reject) => {
        chrome.runtime.sendMessage(data, response => {
            if (chrome.runtime.lastError) {
                reject(new Error(chrome.runtime.lastError.message));
                return;
            }
            resolve(response);
        });
    });
}

function setBadge(text, type) {
    statusBadge.textContent = text;
    statusBadge.className = "badge " + type;
}

function showReasons(reasons) {
    reasonsList.replaceChildren();

    if (!Array.isArray(reasons) || reasons.length === 0) {
        const item = document.createElement("li");
        item.className = "muted";
        item.textContent = "No reasons were provided by the backend.";
        reasonsList.appendChild(item);
        return;
    }

    for (const reason of reasons) {
        const item = document.createElement("li");
        item.textContent = typeof reason === "string"
            ? reason
            : JSON.stringify(reason);
        reasonsList.appendChild(item);
    }
}

function renderResult(result) {
    if (!result || typeof result !== "object") {
        setBadge("Not analyzed", "neutral");
        scoreText.textContent = "-- / 100";
        scoreBar.style.width = "0%";
        scoreBar.style.background = "#98a2b3";
        statusText.textContent = "No cached result is available.";
        showReasons([]);
        return;
    }

    // Accept the expected risk_score field, with score as a fallback.
    const rawScore = result.risk_score ?? result.score;
    const score = Number(rawScore);
    const hasScore = Number.isFinite(score);

    if (hasScore) {
        const boundedScore = Math.max(0, Math.min(100, score));
        scoreText.textContent = `${boundedScore} / 100`;
        scoreBar.style.width = `${boundedScore}%`;
        scoreBar.style.background =
            boundedScore >= 70 ? "#d92d20" :
            boundedScore >= 40 ? "#dc6803" : "#039855";
    } else {
        scoreText.textContent = "Unavailable";
        scoreBar.style.width = "0%";
        scoreBar.style.background = "#98a2b3";
    }

    const backendStatus = String(
        result.status ?? result.verdict ?? result.label ?? ""
    );
    const normalized = backendStatus.toLowerCase();

    if (normalized.includes("safe") || normalized.includes("benign")) {
        setBadge("Safe", "safe");
        statusText.textContent = backendStatus || "No threat indicated.";
    } else if (
        normalized.includes("suspicious") ||
        normalized.includes("phish") ||
        normalized.includes("malicious") ||
        normalized.includes("danger")
    ) {
        setBadge("Suspicious", "danger");
        statusText.textContent = backendStatus;
    } else if (hasScore && score >= 70) {
        setBadge("High risk", "danger");
        statusText.textContent = backendStatus || "High risk score returned.";
    } else if (hasScore && score >= 40) {
        setBadge("Review", "warning");
        statusText.textContent = backendStatus || "Review this website carefully.";
    } else if (hasScore) {
        setBadge("Low risk", "safe");
        statusText.textContent = backendStatus || "Low risk score returned.";
    } else {
        setBadge("Analyzed", "neutral");
        statusText.textContent = backendStatus || "Analysis received.";
    }

    const reasons = result.reasons ?? result.breakdown ?? result.details;
    showReasons(reasons);
}

async function getCurrentTabURL() {
    const tabs = await chrome.tabs.query({
        active: true,
        currentWindow: true
    });

    return tabs[0]?.url || "";
}

async function loadAnalysis() {
    message.textContent = "";
    currentURL = await getCurrentTabURL();
    siteUrl.textContent = currentURL || "This page URL is unavailable.";

    if (!currentURL.startsWith("http://") &&
        !currentURL.startsWith("https://")) {
        renderResult(null);
        message.textContent = "Chrome internal pages cannot be analyzed.";
        refreshButton.disabled = true;
        return;
    }

    refreshButton.disabled = false;
    const response = await sendMessage({
        type: "GET_ANALYSIS",
        url: currentURL
    });

    if (!response?.ok) {
        throw new Error(response?.error || "Could not retrieve analysis.");
    }

    renderResult(response.result);
}

refreshButton.addEventListener("click", async () => {
    refreshButton.disabled = true;
    message.textContent = "Analyzing page...";

    try {
        const response = await sendMessage({
            type: "ANALYZE_URL",
            url: currentURL
        });

        if (!response?.ok) {
            throw new Error(response?.error || "Analysis failed.");
        }

        renderResult(response.result);
        message.textContent = "Analysis updated.";
    } catch (error) {
        message.textContent = error.message;
    } finally {
        refreshButton.disabled = false;
    }
});

loadAnalysis().catch(error => {
    renderResult(null);
    message.textContent = error.message;
});
