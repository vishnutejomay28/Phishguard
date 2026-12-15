(() => {
    if (window.__linkHoverDetectorInstalled) return;
    window.__linkHoverDetectorInstalled = true;
    let timer, tip, generation = 0;
    const anchorOf = target => target instanceof Element ? target.closest("a[href]") : null;

    function clear() {
        generation++;
        clearTimeout(timer);
        tip?.remove();
        tip = null;
    }

    function show(text, color = "#20324a") {
        if (!tip) {
            tip = document.createElement("div");
            tip.style.cssText = "all:initial;position:fixed;bottom:18px;right:18px;z-index:2147483647;pointer-events:none";
            const box = document.createElement("div");
            box.style.cssText = "font:600 14px/1.5 system-ui;color:white;padding:12px 16px;border-radius:10px;max-width:min(370px,80vw);overflow-wrap:anywhere;box-shadow:0 4px 18px #0003";
            tip.attachShadow({mode:"open"}).append(box);
            document.documentElement.append(tip);
        }
        const box = tip.shadowRoot.firstChild;
        box.textContent = "PhishGuard · " + text;
        box.style.background = color;
    }

    document.addEventListener("pointerover", event => {
        const anchor = anchorOf(event.target);
        if (!event.isTrusted || !anchor || anchorOf(event.relatedTarget) === anchor) return;
        clear();
        const href = anchor.href;
        if (typeof href !== "string" || !/^https?:\/\//i.test(href)) return;
        const id = generation;
        timer = setTimeout(async () => {
            if (id !== generation || !anchor.isConnected || anchor.href !== href) return;
            const host = new URL(href).hostname;
            show("Checking " + host + "…");
            try {
                const reply = await chrome.runtime.sendMessage({ type: "LINK_HOVER", url: href });
                if (id !== generation) return;
                if (!anchor.isConnected || anchor.href !== href) return clear();
                if (!reply?.ok) return show(reply?.error || "Scan unavailable");
                const { risk_level: level, risk_score: score, partial } = reply.result;
                const colors = { high: "#a72220", medium: "#934b07", low: "#09644d" };
                show(host + " · " + (level === "unknown" ? "Unknown" : level + " risk") +
                    " · " + score + "/100" + (partial ? " · partial" : "") +
                    (reply.cached ? " · cached" : ""), colors[level]);
            } catch {
                if (id === generation) show("Extension unavailable. Reload the page.");
            }
        }, 400);
    }, true);

    document.addEventListener("pointerout", event => {
        const anchor = anchorOf(event.target);
        if (anchor && anchor !== anchorOf(event.relatedTarget)) clear();
    }, true);
    window.addEventListener("blur", clear);
    window.addEventListener("pagehide", clear);
})();
