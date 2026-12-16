"""Refuse commands that have no place in a coding task.

This is a second layer, not a security control: shell can always be obfuscated. The container is what
keeps the host safe. These rules stop obvious waste early and give the model a clear reason.
"""
import re

_START = r"(?:^|[;&|\n(]\s*)"  # the word is being run as a command, not merely mentioned
_RULES = [
    ("fork bomb", r"(\w+|:)\s*\(\s*\)\s*\{[^}]*?\1\s*\|\s*\1\s*&"),
    ("deleting the whole filesystem", _START + r"rm\s+(?:-\S+\s+)*(?:/|/\*)(?:\s|$|[;&|])"),
    ("formatting or overwriting a device", _START + r"(?:mkfs\S*\s|dd\s[^;&|]*\bof=/dev/(?!null\b|zero\b))"),
    ("changing system state", _START + r"(?:shutdown|reboot|halt|poweroff|mount|umount)\b"),
    ("privilege escalation", _START + r"(?:sudo|su)\s"),
    ("reaching the Docker host", r"docker\.sock|/proc/sysrq-trigger"),
    ("cryptocurrency mining", r"\b(?:xmrig|minerd|cpuminer)\b|stratum\+tcp://"),
]
_COMPILED = [(reason, re.compile(pattern)) for reason, pattern in _RULES]


def check_command(command: str) -> str | None:
    """Reason the command is refused, or None if it may run."""
    return next((reason for reason, pattern in _COMPILED if pattern.search(command)), None)
