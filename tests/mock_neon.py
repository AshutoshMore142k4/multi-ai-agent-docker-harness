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


CODE = """def fizzbuzz(i):
    if i % 15 == 0:
        return "FizzBuzz"
    if i % 3 == 0:
        return "Fizz"
    if i % 5 == 0:
        return "Buzz"
    return i


if __name__ == "__main__":
    for i in range(1, 16):
        print(fizzbuzz(i))
"""

TEST = """from fizzbuzz import fizzbuzz


def test_fizzbuzz():
    assert [fizzbuzz(i) for i in (1, 3, 5, 15)] == [1, "Fizz", "Buzz", "FizzBuzz"]
"""


def _planner(messages):
    return json.dumps({
        "steps": ["Write app/fizzbuzz.py with a fizzbuzz() function", "Run it and check the output"],
        "acceptance_checks": ["The script prints FizzBuzz for 15", "There is a passing pytest test"],
    })


def _coder(messages, done):
    # First pass: write, run, hit a blocked path (the error is fed back), list files.
    # After the reviewer's feedback: add the missing test and run it.
    first = [
        [_call("write_file", {"path": "app/fizzbuzz.py", "content": CODE})],
        [_call("run_command", {"command": "python3 app/fizzbuzz.py | tail -3"})],
        [_call("read_file", {"path": "../../etc/passwd"})],
        [_call("list_files", {})],
    ]
    second = [
        [_call("write_file", {"path": "app/test_fizzbuzz.py", "content": TEST})],
        [_call("run_command", {"command": "cd app && python3 -m pytest -q"})],
    ]
    if not any(m["role"] == "user" and m["content"].startswith("The reviewer") for m in messages):
        return first[done] if done < len(first) else "Created app/fizzbuzz.py and ran it."
    step = done - len(first)
    return second[step] if step < len(second) else "Added app/test_fizzbuzz.py. The test passes."


def _reviewer(messages, done):
    if done == 0:
        return [_call("run_command", {"command": "ls app && python3 app/fizzbuzz.py | tail -1"})]
    seen = [m["content"] for m in messages if m["role"] == "tool"][-1]
    if "test_fizzbuzz.py" in seen:
        return json.dumps({"verdict": "approve", "reasons": ["Output is correct and the test is present."]})
    return json.dumps({"verdict": "revise", "reasons": ["There is no pytest test. Add app/test_fizzbuzz.py."]})


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    assert request.headers.get("authorization") == "Bearer test-gateway-token"
    messages = body["messages"]
    role = messages[0]["content"]
    done = sum(m["role"] == "tool" for m in messages)
    if role.startswith("You are the planner"):
        assert not body.get("tools"), "the planner gets no tools"
        reply = _planner(messages)
    else:
        assert body.get("tools"), "harness must send tool schemas"
        reply = _coder(messages, done) if role.startswith("You are the coder") else _reviewer(messages, done)
    if isinstance(reply, str):
        msg, finish = {"role": "assistant", "content": reply}, "stop"
    else:
        msg, finish = {"role": "assistant", "content": None, "tool_calls": reply}, "tool_calls"
    return {"id": "chatcmpl-test", "object": "chat.completion", "created": int(time.time()),
            "model": body["model"], "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
            "usage": {"prompt_tokens": 400, "completion_tokens": 100, "total_tokens": 500}}
