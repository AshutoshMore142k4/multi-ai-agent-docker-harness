"""The ONLY file that knows which LLM provider we use.

Default: Neon AI Gateway (OpenAI-compatible chat completions at <NEON_AI_GATEWAY_BASE_URL>/v1).
Fallback: plain OpenAI if OPENAI_API_KEY is set and the gateway vars are not.
"""
import os
from functools import lru_cache

from openai import OpenAI


@lru_cache(maxsize=1)
def _client():
    base = os.getenv("NEON_AI_GATEWAY_BASE_URL")
    if base:  # env pull gives the bare host; we append the chat-completions route
        return OpenAI(base_url=base.rstrip("/") + "/v1", api_key=os.environ["NEON_AI_GATEWAY_TOKEN"])
    return OpenAI()  # reads OPENAI_API_KEY


def _model():
    # each provider needs a default it actually serves
    return os.getenv("FORGE_MODEL") or ("gpt-oss-120b" if os.getenv("NEON_AI_GATEWAY_BASE_URL") else "gpt-5-mini")


def chat(messages, tools):
    """One LLM call. Returns the assistant message (with .content and .tool_calls)."""
    response = _client().chat.completions.create(
        model=_model(),
        messages=messages,
        tools=tools,
    )
    return response.choices[0].message
