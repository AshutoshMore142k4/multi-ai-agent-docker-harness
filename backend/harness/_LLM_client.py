"""The ONLY file that knows which LLM provider we use.

Default: Neon AI Gateway (OpenAI-compatible chat completions at <NEON_AI_GATEWAY_BASE_URL>/v1).
Fallback: plain OpenAI if OPENAI_API_KEY is set and the gateway vars are not.
"""
from functools import lru_cache

from openai import OpenAI

from config import get_settings
from observability import metrics, span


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


def _as_text(content):
    """Some reasoning models return a list of parts instead of a string; keep the text ones."""
    if isinstance(content, list):
        return "".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return content


def chat(messages, tools=None, model=None):
    """One LLM call. Returns the assistant message (.content, .tool_calls) and the tokens it cost."""
    model = model or get_settings().model
    request = {"model": model, "messages": messages}
    if tools:
        request["tools"] = tools
    attributes = {"gen_ai.operation.name": "chat", "gen_ai.request.model": model}
    with span(f"chat {model}", attributes) as current, metrics.LLM_SECONDS.labels(model).time():
        try:
            response = _client().chat.completions.create(**request)
        except Exception as e:
            metrics.LLM_ERRORS.labels(model, type(e).__name__).inc()
            raise
        usage = response.usage
        if usage:
            current.set_attribute("gen_ai.usage.input_tokens", usage.prompt_tokens)
            current.set_attribute("gen_ai.usage.output_tokens", usage.completion_tokens)
            metrics.LLM_TOKENS.labels(model, "input").inc(usage.prompt_tokens)
            metrics.LLM_TOKENS.labels(model, "output").inc(usage.completion_tokens)
    message = response.choices[0].message
    message.content = _as_text(message.content)
    return message, usage.total_tokens if usage else 0
