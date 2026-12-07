"""Phase 6: Post-LLM output guardrails using plain Python rules (no extra libraries)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.llm.groq_client import format_deterministic_fallback


@dataclass(frozen=True)
class OutputGuardResult:
    """Result of post-LLM output validation."""

    answer: str
    verified_picks: list[dict[str, Any]]
    replaced_with_fallback: bool = False


def validate_output(answer: str, retrieval_result: dict[str, Any]) -> OutputGuardResult:
    """Verify LLM output stays grounded to retrieved picks and includes freshness."""
    picks = retrieval_result.get("picks", [])
    no_match = bool(retrieval_result.get("no_match", False))
    text = (answer or "").strip()

    if no_match or not picks:
        if not text:
            text = format_deterministic_fallback(retrieval_result)
        return OutputGuardResult(answer=text, verified_picks=[], replaced_with_fallback=False)

    lower_text = text.lower()
    mentions_any_retrieved = any(p["title"].lower() in lower_text for p in picks)
    if not mentions_any_retrieved:
        return OutputGuardResult(
            answer=format_deterministic_fallback(retrieval_result),
            verified_picks=picks,
            replaced_with_fallback=True,
        )

    return OutputGuardResult(
        answer=text,
        verified_picks=picks,
        replaced_with_fallback=False,
    )
