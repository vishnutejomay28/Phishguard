const byId = id => document.getElementById(id);
const refresh = byId("refreshButton");
const labels = {
    high: ["High risk", "danger", "#b42318", "Avoid entering personal information."],
    medium: ["Medium risk", "warning", "#b54708", "Verify the address before proceeding."],
    low: ["Low risk", "safe", "#067647", "Few warning signs. Check the address before signing in."],
    unknown: ["Unknown", "neutral", "#667085", "Insufficient evidence to classify this site."]
};

function status(label, type, description, score = null, color = "#667085") {
    byId("statusBadge").textContent = label;
    byId("statusBadge").className = "badge " + type;
    byId("scoreText").textContent = (score ?? "--") + " / 100";
    byId("scoreBar").style.width = (score ?? 0) + "%";
    byId("scoreBar").style.background = color;
    byId("statusText").textContent = description;
    byId("checks").replaceChildren();
    byId("reasonsList").replaceChildren();
}

function append(parent, tag, text) {
    const item = document.createElement(tag);
    item.textContent = text;
    byId(parent).appendChild(item);
}

function renderResult(result) {
    const [title, type, color, description] = labels[result.risk_level];
    status(title, type, description, result.risk_score, color);
    const { domain_age: age, dns, tls } = result.features;
    const unavailable = check => (check.error || "unavailable").replaceAll("_", " ");
    for (const [name, value] of [
        ["Registration age", age.available ? age.domain_age_days + " days" : unavailable(age)],
        ["DNS", dns.available ? dns.addresses.length + " public IP(s)" : unavailable(dns)],
        ["TLS", tls.valid ? tls.version + " · verified" : unavailable(tls)]
    ]) {
        append("checks", "dt", name);
        append("checks", "dd", value);
    }
    for (const item of result.reasons) {
        append("reasonsList", "li", "+" + item.points + " · " + item.reason);
    }
    if (!result.reasons.length) append("reasonsList", "li", "No points from completed checks.");
}

async function loadAnalysis(force) {
    refresh.disabled = true;
    const message = byId("message");
    message.textContent = "";
    message.className = "message";
    status("Checking", "neutral", "Waiting for FastAPI…");
    try {
        const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
        if (!/^https?:\/\//i.test(tab?.url || "")) {
            byId("siteUrl").textContent = "Unsupported tab";
            status("Unavailable", "neutral", "Open an HTTP or HTTPS page to scan it.");
            return;
        }
        byId("siteUrl").textContent = new URL(tab.url).host;
        const reply = await chrome.runtime.sendMessage({
            type: force ? "ANALYZE_URL" : "GET_ANALYSIS", url: tab.url
        });
        if (!reply?.ok) throw new Error(reply?.error || "No response from the extension.");
        renderResult(reply.result);
        message.textContent = (reply.cached ? "Cached result" : "Fresh scan") +
            (reply.result.partial ? " · Partial result. Some checks were unavailable." : " · All applicable checks completed.");
    } catch (error) {
        status("Unavailable", "neutral", "No current score.");
        message.className = "message error";
        message.textContent = error.message;
    } finally {
        refresh.disabled = false;
    }
}

refresh.addEventListener("click", () => loadAnalysis(true));
loadAnalysis(false);
