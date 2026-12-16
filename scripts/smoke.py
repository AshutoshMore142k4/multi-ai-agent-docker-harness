"""Check a running stack from outside: start a run, wait, download the files."""
import io
import sys
import time
import zipfile

import httpx

API = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"

pid = httpx.post(f"{API}/projects", json={"prompt": "Write FizzBuzz to 15, add a test"}, timeout=30).json()["id"]
for _ in range(120):
    run = httpx.get(f"{API}/projects/{pid}", timeout=30).json()
    if run["status"] not in ("queued", "running"):
        break
    time.sleep(1)
assert run["status"] == "done", run
url = httpx.get(f"{API}/projects/{pid}/download", timeout=30).json()["url"]
names = zipfile.ZipFile(io.BytesIO(httpx.get(url, timeout=30).content)).namelist()
assert "app/fizzbuzz.py" in names, names
print("smoke test passed:", names)
