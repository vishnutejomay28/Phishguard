# PhishGuard backend

PhishGuard combines URL features, registration age, DNS and TLS into an explainable
heuristic score. There is no trained model, reputation feed or Chrome extension in
this version.

## Run on Windows

Use Python 3.11 or later. From the repository root in PowerShell, run

```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m unittest discover -v
.\venv\Scripts\python.exe demo.py
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs and expand **POST /analyze**. Select **Try it out**
and submit `{"url":"https://example.com"}`. Alternatively, in a second PowerShell window run

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/analyze -ContentType application/json -Body '{"url":"https://example.com"}' | ConvertTo-Json -Depth 8
```

## Two-minute demo

1. Run `demo.py` to show scores from the actual FastAPI route in process. Network
   evidence is simulated. The four benign controls score 0. An eight-day
   registration scores 30. Three historical PayPal phishing hosts score 60,
   60 and 35 even with a simulated valid certificate. Do not visit these sites.
   [Source for historical hostnames](https://www.netcraft.com/blog/certificate-authorities-issue-hundreds-of-deceptive-ssl-certificates-to-fraudsters).
2. In Swagger, submit the example above. Expand `features.domain_age`, `features.dns`
   and `features.tls`. Explain that a certificate authenticates the hostname and
   does not establish who operates the business. Show the reasons and point values.
3. Submit `{"url":"ftp://example.com"}` for validation error 422. Submit
   `{"url":"https://127.0.0.1"}` to demonstrate that private targets receive no
   TLS connection. Show `partial` and `unknown`, then repeat the original request.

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
