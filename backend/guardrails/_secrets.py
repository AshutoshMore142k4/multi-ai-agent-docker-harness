"""Find and redact credentials. Only high-precision patterns: a false positive would corrupt the model's code."""
import re

_PATTERNS = {
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
    "AWS access key": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b",
    "API key": r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}",
    "Neon credential": r"\b(?:npg_[A-Za-z0-9]{12,}|napi_[a-z0-9]{32,})\b",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "JWT": r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}",
    "password in URL": r"(?<=://)[^\s:/@'\"]{1,64}:[^\s:/@'\"{}$<>]{8,}(?=@)",
}
_COMPILED = [(name, re.compile(pattern, re.DOTALL)) for name, pattern in _PATTERNS.items()]


def find_secret(text: str) -> str | None:
    """Name of the first kind of credential found, or None."""
    return next((name for name, pattern in _COMPILED if pattern.search(text)), None)


def redact(text: str) -> str:
    for name, pattern in _COMPILED:
        text = pattern.sub(f"[redacted {name}]", text)
    return text
