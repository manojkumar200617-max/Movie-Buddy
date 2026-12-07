"""Phase 5: Groq free-tier LLM client with deterministic fallback."""

from __future__ import annotations

import time
from typing import Any

from groq import Groq, RateLimitError

from src.config import Settings
from src.llm.prompts import SYSTEM_PROMPT, build_user_prompt


def format_deterministic_fallback(retrieval_result: dict[str, Any]) -> str:
    """Render grounded picks deterministically if Groq is unavailable or rate-limited."""
    if retrieval_result.get("no_match"):
        lines = [retrieval_result.get("message") or "Nothing in the dataset matches."]
        for suggestion in retrieval_result.get("relaxation_suggestions", []):
            lines.append(f"- {suggestion}")
        return "\n".join(lines)

    lines: list[str] = []
    for idx, pick in enumerate(retrieval_result.get("picks", []), 1):
        length_str = (
            f"{pick['runtime_min']} min"
            if pick.get("runtime_min") is not None
            else f"{pick.get('seasons') or '?'} season(s)"
        )
        watch_str = ", ".join(
            f"{w['platform_group']} ({w['access_type']}, checked {w['as_of']})"
            for w in pick.get("where_to_watch", [])[:4]
        )
        lines.append(
            f"{idx}. **{pick['title']}** ({pick['type']}, {pick['release_year']}, "
            f"{pick['language']}, {length_str}, Rating: {pick['rating']}/10, "
            f"Cert: {pick['certification_in']})\n"
            f"   Hook: {pick['hook']}\n"
            f"   Where to watch (IN): {watch_str}\n"
            f"   TMDB: {pick['tmdb_url']}"
        )
    return "\n\n".join(lines)


class GroqGenerator:
    """Wrapper around Groq's free-tier chat completions API."""

    def __init__(
        self,
        api_key: str,
        model: str = "openai/gpt-oss-20b",
        temperature: float = 0.2,
        max_tokens: int = 500,
        timeout: float = 10.0,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.client = Groq(api_key=api_key, timeout=timeout) if api_key else None

    @classmethod
    def from_settings(cls, settings: Settings) -> GroqGenerator:
        """Construct a GroqGenerator from application Settings."""
        return cls(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            temperature=settings.groq_temperature,
            max_tokens=settings.groq_max_tokens,
        )

    def generate(self, query: str, retrieval_result: dict[str, Any]) -> dict[str, Any]:
        """Generate a grounded response from retrieved picks with deterministic fallback."""
        if not self.client:
            return {
                "answer": format_deterministic_fallback(retrieval_result),
                "picks": retrieval_result.get("picks", []),
                "no_match": retrieval_result.get("no_match", False),
                "model": "deterministic-fallback",
                "used_fallback": True,
            }

        user_prompt = build_user_prompt(query, retrieval_result)
        last_error: Exception | None = None

        for attempt in range(2):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                text = (response.choices[0].message.content or "").strip()
                if not text:
                    text = format_deterministic_fallback(retrieval_result)
                return {
                    "answer": text,
                    "picks": retrieval_result.get("picks", []),
                    "no_match": retrieval_result.get("no_match", False),
                    "model": self.model,
                    "used_fallback": False,
                }
            except RateLimitError as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(0.5)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                break

        return {
            "answer": format_deterministic_fallback(retrieval_result),
            "picks": retrieval_result.get("picks", []),
            "no_match": retrieval_result.get("no_match", False),
            "model": f"fallback ({type(last_error).__name__})",
            "used_fallback": True,
        }
