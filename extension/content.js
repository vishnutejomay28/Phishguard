(() => {
console.log("Chrome:", typeof chrome);
console.log("Runtime:", typeof chrome?.runtime);
console.log("SendMessage:", typeof chrome?.runtime?.sendMessage);

  // Prevent duplicate installation if the script is injected more than once.
  if (window.__linkHoverDetectorInstalled) return;
  window.__linkHoverDetectorInstalled = true;

  let lastSentUrl = "";
  let hoverTimer = null;

  function getAnchor(target) {
    if (!(target instanceof Element)) return null;
    return target.closest("a[href]");
  }

  document.addEventListener("pointerover", (event) => {
    const anchor = getAnchor(event.target);
    if (!anchor) return;

    // Ignore movement between child elements inside the same link.
    const previousAnchor = getAnchor(event.relatedTarget);
    if (previousAnchor === anchor) return;

    let url;
    try {
      url = new URL(anchor.href, window.location.href);
    } catch {
      return;
    }

    // Only process normal web links.
    if (url.protocol !== "http:" && url.protocol !== "https:") return;
    if (url.href === lastSentUrl) return;

    clearTimeout(hoverTimer);
    hoverTimer = setTimeout(() => {
      lastSentUrl = url.href;

      const linkInfo = {
        type: "LINK_HOVER",
        url: url.href,
        text: (anchor.innerText || anchor.getAttribute("aria-label") || "").trim().slice(0, 200),
        pageUrl: window.location.href
      };

     try {
    chrome.runtime.sendMessage(linkInfo)
        .then(() => {
            console.log("Message sent successfully:", linkInfo.url);
        })
        .catch((error) => {
            console.error("Message failed:", error);
        });
} catch (error) {
    console.error("Extension context error:", error);
}
    }, 150);
  }, true);

  // Allow the same link to be detected again after the pointer leaves it.
  document.addEventListener("pointerout", (event) => {
    const oldAnchor = getAnchor(event.target);
    const newAnchor = getAnchor(event.relatedTarget);
    if (oldAnchor && oldAnchor !== newAnchor) {
      clearTimeout(hoverTimer);
      lastSentUrl = "";
    }
  }, true);
})();
