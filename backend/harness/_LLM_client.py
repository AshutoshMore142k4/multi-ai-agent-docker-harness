"""The ONLY file that knows which LLM provider we use.

Default: Neon AI Gateway (OpenAI-compatible chat completions at <NEON_AI_GATEWAY_BASE_URL>/v1).
Fallback: plain OpenAI if OPENAI_API_KEY is set and the gateway vars are not.
"""
from functools import lru_cache

from openai import OpenAI

from config import get_settings


@lru_cache(maxsize=1)
def _client():
    settings = get_settings()
    if settings.neon_ai_gateway_base_url:  # env pull gives the bare host; we append the route
        base_url, key = settings.neon_ai_gateway_base_url.rstrip("/") + "/v1", settings.neon_ai_gateway_token
    else:
        base_url, key = None, settings.openai_api_key
    return OpenAI(
        base_url=base_url,
        api_key=key.get_secret_value() if key else None,
        timeout=settings.forge_llm_timeout,
        max_retries=settings.forge_llm_retries,
    )


def chat(messages, tools):
    """One LLM call. Returns the assistant message (.content, .tool_calls) and the tokens it cost."""
    response = _client().chat.completions.create(model=get_settings().model, messages=messages, tools=tools)
    usage = response.usage
    return response.choices[0].message, usage.total_tokens if usage else 0
