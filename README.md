# Phishing Detector — Complete Chrome Extension

This package combines the extension responsibilities:
- Manifest V3 extension setup
- Content script for hovered-link detection
- Local cache using `chrome.storage.local`
- Background service worker for navigation and backend requests
- Popup UI for risk score, status and reasons

## Files
- `manifest.json`
- `background.js`
- `content.js`
- `popup.html`
- `popup.css`
- `popup.js`

## Backend contract
The extension sends:

`POST http://localhost:8000/analyze`

JSON body:

```json
{
  "url": "https://example.com"
}
```

The popup understands these common response fields:
- `risk_score` (or `score`)
- `status` (or `verdict` / `label`)
- `reasons` (or `breakdown` / `details`)

If your FastAPI response uses different field names, update `popup.js` to match it.

## Install / update
1. Start your FastAPI server at `http://localhost:8000`.
2. Open `chrome://extensions`.
3. Turn on Developer mode.
4. If the old extension is loaded from another folder, remove it or use **Load unpacked** to select this extracted folder.
5. Confirm the requested site access permission. This extension needs to inspect visited page URLs and hovered links.
6. Visit an HTTP/HTTPS website.
7. Hover over a link. After a short delay, the content script asks the background worker to analyze it.
8. Click the extension icon to open the popup and view the current tab's cached result.
9. Use **Analyze this page** to request an analysis immediately.

## Testing
- First visit to a URL: service worker console should show a cache miss and FastAPI request.
- Repeat visit within 10 minutes: it should show a cache hit.
- Hover a link: service worker should receive `ANALYZE_URL` and analyze the link destination.
- Click the extension icon: popup should show the current page's analysis if it is cached.

To inspect the worker, open `chrome://extensions` and click **Service worker → Inspect** on the extension card.

## Important limitations
- The extension analyzes and displays results; it does not block navigation or show an interstitial warning page.
- `webNavigation.onCommitted` detects committed main-frame navigations. Some single-page applications change routes without a full navigation; this version does not separately listen for History API state changes.
- Hover analysis is delayed by 500 ms and each exact URL is requested at most once per page load by the content script.
- Results are cached for 10 minutes. Only successful HTTP responses with valid JSON are cached.
- The backend must be running and return JSON. The backend's exact response schema was not included in the project task sheet, so the popup supports common field names and may need adjustment to your actual API response.
- `<all_urls>` and `tabs` are broad permissions. Keep this extension for your own project/testing and review permissions before distributing it.
