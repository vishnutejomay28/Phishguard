# PhishGuard

A Chrome Manifest V3 extension sends web addresses to a local FastAPI server.
One POST /analyze combines URL, domain registration (RDAP), DNS and TLS evidence.
The popup displays the server's heuristic score, level and reasons. The extension
provides warnings. It does not block navigation or use a trained ML model.

## Windows quick start

1. Open the project folder containing this README, start.cmd, app and extension.
   Use Python 3.11+ (tested with 3.14). Install Node.js 20+ for the extension tests.
   No npm install or virtual environment activation is needed.
2. Double-click **start.cmd** or run the following in PowerShell from that folder.

   ~~~powershell
   .\start.cmd
   ~~~

   The launcher creates .venv if missing, checks dependencies, starts Uvicorn
   on 127.0.0.1 port 8000 and sends a real HTTP request for a reserved example.
   Expect "HTTP check passed" and a Chrome tab at http://127.0.0.1:8000/demo.
   A fresh install needs internet for pip. Keep the terminal open. Ctrl+C stops it.
3. In Google Chrome go to chrome://extensions and enable **Developer mode**.
   Disable any older Phishing Detector copy to avoid duplicate scans.
   Choose **Load unpacked** and select the **extension** folder containing
   manifest.json. Pin PhishGuard from the puzzle-piece menu.
4. Reload the demo tab after installation. On later runs only start.cmd is
   needed. After editing extension code, click Reload on the extension card
   and refresh open test pages.

The worker uses http://127.0.0.1:8000/analyze to match the IPv4 server.
Allow site access on the pages you want to test. Chrome internal pages,
extension pages and the Chrome Web Store cannot be used for the hover demo.

## Two-minute review demo

1. Open http://127.0.0.1:8000/demo in Chrome. Click PhishGuard. Explain
   that the local demo address gets **30/100, Medium** from the IP literal
   (+20) and HTTP (+10). Private IPs get no outbound TLS connection.
   The IP has no registration age, so the result is partial.
2. Close the popup. Hover over each row for at least 400 ms and wait for
   the bottom-right preview. You do not need to click. The first row uses
   live network checks. The other three use the real scoring rules offline.

   | Hover target | Expected result | What to explain |
   | --- | --- | --- |
   | example.com | Usually Low with full evidence, possibly Unknown | Missing RDAP, DNS or TLS can make the result partial. |
   | sample.invalid | 0, Unknown | Zero detected points cannot establish safety with missing evidence. |
   | 127.0.0.1 | 30, Medium | HTTP and a numeric host both add points. |
   | paypal-login.example.invalid | 60, High | A brand name paired with a login lure triggers the warning. |

3. Hover over the last row again. Point out **cached**. Open the popup
   to show that it still describes the current tab. Select **Scan again**
   and show the new POST /analyze in the server terminal.
4. For the backend view, open http://127.0.0.1:8000/docs, expand POST /analyze,
   choose **Try it out**, enter `{"url":"https://example.com/"}` and click
   **Execute**. Show features.domain_age, features.dns, features.tls, reasons
   and partial. Change https to ftp to demonstrate a 422 validation error.
5. In a second PowerShell terminal in the same folder run the offline cases.

   ~~~powershell
   .\start.cmd offline
   ~~~

   These call FastAPI in process with simulated DNS, certificate and registration
   evidence. Four benign controls score 0, an eight-day registration scores 30
   and three historical phishing examples score 60, 60 and 35. Do not visit
   the historical sites. [Source of examples](https://www.netcraft.com/blog/certificate-authorities-issue-hundreds-of-deceptive-ssl-certificates-to-fraudsters).
6. Optional failure demo. Stop the server with Ctrl+C. Click **Scan again**
   on the demo tab to show the unavailable state. Restart start.cmd to recover.

## How the components connect

- extension/content.js detects a sustained hover, sends LINK_HOVER and
  dismisses the preview when the pointer leaves. An old response cannot replace
  a newer preview. The web page can imitate or remove in-page notices.
- extension/background.js handles top-frame navigation, history changes,
  hover, popup requests and a seven-second fetch deadline. Simultaneous scans
  of the same URL share a request. GET_ANALYSIS scans on a cache miss.
  ANALYZE_URL bypasses cached results.
- extension/popup.js uses the current tab's URL, risk_level, risk_score,
  partial, features and the individual reason/points pairs. The backend
  controls the thresholds.
- app/main.py validates input and allows Chrome extension CORS preflights.
  app/url_features.py extracts local clues. app/network_features.py runs
  concurrent checks, using app/domain_features.py for age. app/scoring.py
  combines the evidence. The demo page is served by GET /demo.
- **Privacy**. While enabled the extension automatically sends HTTP(S)
  addresses, including paths and queries, to the local server on navigation
  and link hover. It strips fragments and replaces embedded credentials
  with a placeholder. The cache uses hashed keys in chrome.storage.session,
  with a ten-minute lifetime for complete results and 30 seconds for partial
  results. It keeps roughly 100 results and excludes echoed URLs. The backend
  still receives the query. Use a demo profile and disable the extension after
  your review if you don't want automatic analysis. Reserved .invalid and
  .test hosts skip external checks.

## Tests and troubleshooting

~~~powershell
.\start.cmd test
~~~

Expect 13 tests with Node installed. The integration test feeds actual FastAPI
responses to the worker, hover and popup scripts using simulated Chrome APIs.
If Node is missing, that test is skipped. Use the Chrome steps above for a
real browser check. The server and tests can also be run manually.

~~~powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

- **Port 8000 already in use**. Stop the old PhishGuard terminal with Ctrl+C.
  Identify an unknown listener with `Get-NetTCPConnection -LocalPort 8000`
  before deciding what to close. Both the worker and server use port 8000.
- **Cannot reach FastAPI**. Open http://127.0.0.1:8000/ and confirm the
  PhishGuard message. If /demo gives 404, you may be running the older backend.
- **No hover preview**. Check that you selected the integrated extension
  folder, reload it and refresh the page. Check site access and the Service
  worker console on chrome://extensions. Reopen the popup after changing tabs.
- **Unknown or partial**. Inspect the individual checks. Timeouts, offline
  operation, rate limits and unsupported ports can leave evidence unavailable.

## Publish the prepared branch to GitHub

Use the original working folder with the hidden .git directory. A downloaded
ZIP lacks the commit history. The prepared branch uses backend commit 4c1416e,
already included in main through PR #1. The six extension files were imported
from [Frontend at 9960a89](https://github.com/vishnutejomay28/Phishguard/tree/9960a89ff63dbb86e2381553c64b4d0efea3d72f)
under extension/ before integration. Merging the old Frontend branch separately
would add a second copy at the root.

1. Review your work in PowerShell. The prepared integration is already committed.

   ~~~powershell
   git status -sb
   git log --oneline -4
   .\publish.cmd check
   ~~~

   Expect extension-integration. The check fetches GitHub, verifies the source
   branch and backend ancestry, merges origin/main **into your local branch**,
   runs tests and prints the proposed diff. It makes no remote changes.
2. When ready to publish the branch, run

   ~~~powershell
   .\publish.cmd
   ~~~

   This repeats the checks, pushes only extension-integration and opens the
   [comparison page](https://github.com/vishnutejomay28/Phishguard/compare/main...extension-integration?expand=1).
   Sign in to GitHub if prompted. You need write access to the team repository.
3. Verify **base main** and **compare extension-integration**. Review
   **Files changed** for one app/ and one extension/. Click **Create pull
   request**. Suggested title **Connect Chrome extension to PhishGuard FastAPI**.
   Describe your test and demo results, then click **Create pull request**
   on the form. If an open PR exists, open that one.
4. After review and required checks, choose **Merge pull request** and
   **Confirm merge**. Ask a maintainer to merge if the button is restricted.
   Visit [main](https://github.com/vishnutejomay28/Phishguard/tree/main)
   and check that extension/ and app/ are both present.
5. Sync this folder after GitHub shows the merge.

   ~~~powershell
   git fetch origin
   git switch main
   git pull --ff-only origin main
   .\start.cmd test
   ~~~

### If publishing stops

- **Uncommitted files**. Review `git status` and `git diff`. Stage only your
  intended files with `git add -- path`, then `git commit -m "Describe the change"`.
- **Frontend has changed**. Inspect `git diff 9960a89 origin/Frontend`.
  Apply the relevant edits under extension/, test, and update FRONTEND in
  publish.cmd to the reviewed full hash from `git rev-parse origin/Frontend`.
  Commit those changes before retrying.
- **Merge conflict**. Run `git status`. In VS Code open each conflicted file.
  Current is your integration and Incoming is main. Keep the needed parts
  from both, remove the conflict markers, save and run `git add -- path`
  for each resolved file. Then run `git merge --continue` and repeat the
  checks. To abandon an in-progress merge use `git merge --abort`.
- **Push rejected**. Verify your account and collaborator access. If another
  contributor updated your branch, fetch and inspect both histories before
  merging. Avoid force-pushing. If GitHub shows no changes to compare,
  check the branch names, the push output and `git diff --stat origin/main...HEAD`.
  An empty diff may mean the work is already merged.

## Behavior and limits

- URL checks run locally. RDAP uses the registrable domain from the packaged
  suffix list. In parallel, the system resolver obtains IPv4/IPv6 addresses.
  HTTPS checks use the first public address on port 443 with the original
  hostname for certificate verification. Mixed public/private answers are skipped.
  No page content is fetched. DNS, the RDAP provider and the TLS peer can see
  the relevant hostname or domain. Avoid submitting secrets since the URL is echoed.
- DNS has a two-second deadline. DNS plus TLS share four seconds while RDAP
  runs within its own four-second budget. Up to 16 blocking operations can run.
  A timed-out OS call holds its slot until it finishes. Saturation returns
  `busy`. Failures produce HTTP 200 with per-check errors and partial results.
- Scores are capped at 100. Medium starts at 30, high at 60. A lower score
  with missing evidence is unknown. Missing DNS, RDAP and timeout results
  contribute zero. An invalid certificate adds 30, plain HTTP adds 10.
  Registration under 30 days adds 30, 30–179 days adds 10.
- The original 25-point brand penalty left all three historical examples low.
  Normalized exact matches and brand-plus-lure matches now add 60, fuzzy
  matches add 35. These cases were used for tuning and cannot estimate
  real-world accuracy. Legitimate lookalikes can trigger warnings and phishing
  on compromised sites can score low. See app/scoring.py for all weights.
- Keep the service local. No authentication or public deployment is included.
