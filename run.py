"""Start the local API, check its HTTP response, then open the demo in Chrome."""
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.request

import uvicorn

BASE = "http://127.0.0.1:8000"


def check_server(server):
    for _ in range(300):
        if server.started:
            break
        time.sleep(.1)
    else:
        print("Server is taking longer than expected. Open", BASE + "/demo", flush=True)
        return
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        request = urllib.request.Request(
            BASE + "/analyze", data=b'{"url":"https://paypal-login.example.invalid/"}',
            headers={"Content-Type": "application/json"})
        with opener.open(request, timeout=8) as response:
            result = json.load(response)
        if (result.get("risk_level"), result.get("risk_score")) != ("high", 60):
            print("Unexpected demo score. Check the backend version.", flush=True)
            return
    except (OSError, ValueError) as error:
        print("HTTP check failed:", error, flush=True)
        return
    print("HTTP check passed. Open", BASE + "/demo", "in Chrome.", flush=True)
    for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if root not in os.environ:
            continue
        chrome = Path(os.environ[root]) / "Google/Chrome/Application/chrome.exe"
        if chrome.is_file():
            subprocess.Popen([str(chrome), BASE + "/demo"])
            break


if __name__ == "__main__":
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=8000))
    threading.Thread(target=check_server, args=(server,), daemon=True).start()
    server.run()
