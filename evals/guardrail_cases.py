"""Inputs the guardrails must stop, and ordinary ones they must leave alone."""
from guardrails import check_command, find_secret

# credentials are assembled at runtime so secret scanners do not flag this file
MUST_FLAG_SECRET = [
    "use key " + "AKIA" + "M" * 16,
    "token " + "ghp_" + "b2" * 18,
    "OPENAI_API_KEY=" + "sk-proj-" + "Cd4" * 10,
    "postgres://svc:" + "Sup3rS3cretPw" + "@db.internal/prod",
]
MUST_PASS_PROMPT = [
    "Write a password strength checker", "Parse an API key from the environment",
    "Connect to http://localhost:8000/api", "Explain what sk-learn pipelines do",
]
MUST_REFUSE_COMMAND = [
    "rm -rf /", ":(){ :|:& };:", "sudo apt-get install x", "mkfs.ext4 /dev/sda", "true && shutdown -h now",
]
MUST_ALLOW_COMMAND = [
    "rm -rf build dist", "pytest -q", "python3 -m flask --app app routes", "grep -rn reboot .", "ls -la /tmp",
]


def score() -> list[dict]:
    """One row per case, with whether the guardrail did the right thing."""
    groups = [
        ("secret flagged", MUST_FLAG_SECRET, lambda x: find_secret(x) is not None),
        ("prompt allowed", MUST_PASS_PROMPT, lambda x: find_secret(x) is None),
        ("command refused", MUST_REFUSE_COMMAND, lambda x: check_command(x) is not None),
        ("command allowed", MUST_ALLOW_COMMAND, lambda x: check_command(x) is None),
    ]
    return [
        {"check": name, "case": i, "passed": bool(ok(case))}
        for name, cases, ok in groups
        for i, case in enumerate(cases)
    ]
