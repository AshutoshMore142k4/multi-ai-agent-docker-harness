"""Structured replies from the planner and reviewer, validated before anything uses them."""
from typing import Literal

from pydantic import BaseModel, Field, ValidationError


class Plan(BaseModel):
    steps: list[str] = Field(min_length=1, max_length=12)
    acceptance_checks: list[str] = Field(min_length=1, max_length=12)


class Verdict(BaseModel):
    verdict: Literal["approve", "revise"]
    reasons: list[str] = Field(default_factory=list, max_length=12)


def parse[T: BaseModel](schema: type[T], text: str | None) -> tuple[T | None, str]:
    """Read the JSON object in a reply (models often wrap it in prose or code fences)."""
    text = text or ""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None, "no JSON object in the reply"
    try:
        return schema.model_validate_json(text[start : end + 1]), ""
    except ValidationError as e:
        return None, "; ".join(f"{'.'.join(map(str, x['loc'])) or 'reply'}: {x['msg']}" for x in e.errors())
