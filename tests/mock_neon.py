"""Local stand-ins for two Neon services, for offline end-to-end tests only.

- POST /v1/chat/completions : an OpenAI-compatible "AI Gateway" that scripts a tiny agent run
- GET  /jwks.json           : a JWKS like Neon Auth's, plus /mint?sub=... to issue test JWTs

Run: uvicorn mock_neon:app --port 5002   (from tests/)
"""
import json
import time
import uuid

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI, Request

app = FastAPI()
ISSUER = "http://127.0.0.1:5002"
_key = Ed25519PrivateKey.generate()
_kid = "test-key"


@app.get("/jwks.json")
def jwks():
    pub = json.loads(jwt.algorithms.OKPAlgorithm.to_jwk(_key.public_key()))
    pub.update({"kid": _kid, "alg": "EdDSA", "use": "sig"})
    return {"keys": [pub]}


@app.get("/mint")
def mint(sub: str):
    now = int(time.time())
    token = jwt.encode({"sub": sub, "iss": ISSUER, "aud": ISSUER, "iat": now, "exp": now + 900},
                       _key, algorithm="EdDSA", headers={"kid": _kid})
    return {"token": token}


def _call(name, args):
    return {"id": f"call_{uuid.uuid4().hex[:8]}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    assert body.get("tools"), "harness must send tool schemas"
    assert request.headers.get("authorization") == "Bearer test-gateway-token"
    tool_msgs = [m for m in body["messages"] if m["role"] == "tool"]
    n = len(tool_msgs)
    # Scripted run: write a file, run it, hit a bad path (error is fed back), list files, finish.
    script = [
        [_call("write_file", {"path": "app/fizzbuzz.py", "content":
            "for i in range(1, 16):\n    print('FizzBuzz' if i % 15 == 0 else 'Fizz' if i % 3 == 0 "
            "else 'Buzz' if i % 5 == 0 else i)\n"})],
        [_call("run_command", {"command": "python3 app/fizzbuzz.py | tail -3"})],
        [_call("read_file", {"path": "../../etc/passwd"})],
        [_call("list_files", {})],
    ]
    if n < len(script):
        msg = {"role": "assistant", "content": None, "tool_calls": script[n]}
        finish = "tool_calls"
    else:
        last = tool_msgs[-1]["content"] if tool_msgs else ""
        msg = {"role": "assistant", "content": f"Created app/fizzbuzz.py and ran it. Files:\n{last}"}
        finish = "stop"
    return {"id": "chatcmpl-test", "object": "chat.completion", "created": int(time.time()),
            "model": body["model"], "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
