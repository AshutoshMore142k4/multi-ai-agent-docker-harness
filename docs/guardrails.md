# Guardrails and validation

**The container is the security boundary.** Everything else here reduces leaks, abuse and cost on top of it.

## Sandbox

| Limit | Value |
| --- | --- |
| Network | none |
| User | uid 1000, all capabilities dropped, `no-new-privileges` |
| Memory / swap | 512 MB, no extra swap |
| CPU / processes | 1 CPU, 128 processes |
| Single file size | 100 MB |
| `/tmp` | 128 MB tmpfs |
| Command time | 30 s (less if the run is nearly out of time) |
| Output returned | last 8,000 characters |
| Workspace export | 50 MB |

Total disk use of the workspace is **not** capped.

## Input

| Check | Result |
| --- | --- |
| Prompt empty, over 4,000 characters, or with control characters | `422` |
| Prompt contains a recognisable credential | `422` |
| Project id is not a UUID | `422` |
| Too many active runs, or too many in the last hour | `429` |

## Model output

- Tool arguments are validated against a strict Pydantic model; unknown fields and wrong types go back to the model as an error.
- A role cannot use a tool it was not offered, even if the model asks for it.
- Planner and reviewer JSON is validated, with one repair attempt. An invalid verdict never counts as approval.
- A short command policy refuses destructive commands (`backend/guardrails/_policy.py`). Shell can be obfuscated: treat this as a convenience, not protection.

## Secrets and prompt injection

Private keys, AWS keys, GitHub and Slack tokens, `sk-` API keys, Neon credentials, JWTs and passwords inside URLs are redacted from tool output, tool arguments, answers and logs before they are stored or sent back to the model. An arbitrary password with no recognisable shape is not detected.

Tool output is wrapped in `<tool_output>` tags and every role is told it is data. This lowers the risk of prompt injection; it does not remove it. The sandbox has no network and no credentials, which limits what an injected instruction can do.

## Budgets

Per run: model turns, total tokens and wall-clock time. Tokens are counted after each call, so a single call can overshoot. Cancel and time limits are checked between calls: a model call or command already in flight finishes first.
