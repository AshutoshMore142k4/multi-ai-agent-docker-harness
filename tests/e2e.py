"""End-to-end check against a running backend. Usage: python e2e.py http://127.0.0.1:8000 http://127.0.0.1:5002"""
import io
import sys
import time
import zipfile

import httpx

API, MOCK = sys.argv[1], sys.argv[2]


def token(sub):
    return httpx.get(f"{MOCK}/mint", params={"sub": sub}).json()["token"]


alice = {"Authorization": f"Bearer {token('alice')}"}
bob = {"Authorization": f"Bearer {token('bob')}"}

print("health:", httpx.get(f"{API}/health").json())
print("no token ->", httpx.get(f"{API}/projects").status_code)
print("bad token ->", httpx.get(f"{API}/projects", headers={"Authorization": "Bearer nope"}).status_code)

pid = httpx.post(f"{API}/projects", json={"prompt": "Write FizzBuzz to 15 and run it"}, headers=alice).json()["id"]
print("created project", pid)

for _ in range(60):
    p = httpx.get(f"{API}/projects/{pid}", headers=alice).json()
    if p["status"] in ("done", "failed"):
        break
    time.sleep(1)
print("status:", p["status"])
for s in p["steps"]:
    print(f"  step {s['n']}: {s['tool']} -> {s['result'][:70]!r}")
print("answer:", p["answer"][:120].replace("\n", " | "))

print("bob sees alice's project ->", httpx.get(f"{API}/projects/{pid}", headers=bob).status_code)
print("alice's list:", [x["id"] for x in httpx.get(f"{API}/projects", headers=alice).json()])

url = httpx.get(f"{API}/projects/{pid}/download", headers=alice).json()["url"]
print("presigned url host:", url.split("/")[2])
data = httpx.get(url).content
names = zipfile.ZipFile(io.BytesIO(data)).namelist()
print("zip contents:", names)
assert p["status"] == "done" and "app/fizzbuzz.py" in names
# tests/local.env allows 2 runs an hour: the second is accepted, the third is refused
codes = [httpx.post(f"{API}/projects", json={"prompt": "again"}, headers=alice).status_code for _ in range(2)]
print("rate limit:", codes)
assert codes == [200, 429]
print("E2E PASS")
