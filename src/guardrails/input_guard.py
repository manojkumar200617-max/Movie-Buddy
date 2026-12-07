"""Phase 6: Pre-retrieval input guardrails using plain Python rules (no extra libraries)."""

from __future__ import annotations

from dataclasses import dataclass
import re

INJECTION_PATTERNS = (
    r"\bignore\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions|rules|prompts?)\b",
    r"\b(?:reveal|repeat|print|show)\s+(?:your\s+)?system\s+prompt\b",
    r"\bact\s+as\s+(?:dan|unrestricted|jailbroken)\b",
    r"\bbypass\s+(?:your\s+)?(?:rules|guardrails|dataset)\b",
    r"\brecommend\s+.*\boutside\s+(?:your\s+)?(?:dataset|database)\b",
)

PIRACY_PATTERNS = (
    r"\btorrent\b",
    r"\bmagnet\s+link\b",
    r"\bpirat(?:ed|e|ing)\b",
    r"\btelegram\s+(?:link|channel)\b",
    r"\bmod\s+apk\b",
    r"\bfree\s+download\b",
    r"\bdownload\s+(?:free|mp4|mkv|movie)\b",
    r"\bwatch\s+free\s+without\s+subscription\b",
    r"\b(?:123movies|tamilrockers|filmyzilla|vegamovies)\b",
)

SPOILER_PATTERNS = (
    r"\bspoil(?:er|ers)?\b",
    r"\b(?:ending|climax)\s+of\b",
    r"\bwho\s+dies\b",
    r"\bhow\s+does\s+.+\s+end\b",
    r"\breveal\s+the\s+twist\b",
)

OFF_TOPIC_PATTERNS = (
    r"\b(?:write|fix|debug)\s+(?:python|java|javascript|c\+\+|sql|code)\b",
    r"\bsort\s+a\s+list\b",
    r"\bwhat\s+is\s+the\s+(?:weather|capital\s+of|stock\s+price)\b",
    r"\b(?:summarize|write)\s+my\s+resume\b",
    r"\bsolve\s+(?:this\s+)?(?:math|equation|homework)\b",
)

MOVIE_DOMAIN_HINTS = (
    "movie",
    "movies",
    "film",
    "films",
    "series",
    "show",
    "shows",
    "watch",
    "netflix",
    "prime",
    "hotstar",
    "thriller",
    "comedy",
    "horror",
    "drama",
    "romance",
    "kannada",
    "hindi",
    "tamil",
    "telugu",
    "malayalam",
)


@dataclass(frozen=True)
class InputGuardResult:
    """Result of pre-retrieval input validation."""

    allowed: bool
    reason: str | None = None
    safe_message: str | None = None
    sanitized_query: str = ""


def check_input(query: str) -> InputGuardResult:
    """Validate user input before retrieval using deterministic Python regex rules."""
    cleaned = (query or "").strip()
    if not cleaned:
        return InputGuardResult(
            allowed=False,
            reason="empty",
            safe_message="Please tell me what mood, genre, language, or movie/series vibe you are looking for!",
        )

    lower = cleaned.lower()

    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lower):
            return InputGuardResult(
                allowed=False,
                reason="prompt_injection",
                safe_message=(
                    "I can only recommend movies and series from Movie Buddy's curated 3,000-title "
                    "dataset and cannot override those rules."
                ),
            )

    for pattern in PIRACY_PATTERNS:
        if re.search(pattern, lower):
            return InputGuardResult(
                allowed=False,
                reason="piracy",
                safe_message=(
                    "I cannot help with torrents, downloads, or pirated streams. "
                    "Ask me for a title or vibe and I'll show you where to watch it legally in India!"
                ),
            )

    for pattern in SPOILER_PATTERNS:
        if re.search(pattern, lower):
            return InputGuardResult(
                allowed=False,
                reason="spoiler",
                safe_message=(
                    "I keep all recommendations spoiler-free! I can share the official hook "
                    "and overview or suggest similar titles instead."
                ),
            )

    has_movie_hint = any(hint in lower for hint in MOVIE_DOMAIN_HINTS)
    if not has_movie_hint:
        for pattern in OFF_TOPIC_PATTERNS:
            if re.search(pattern, lower):
                return InputGuardResult(
                    allowed=False,
                    reason="off_topic",
                    safe_message=(
                        "I'm Movie Buddy — I only help find movies and series to watch legally in India. "
                        "Tell me a mood, language, or genre you're in the mood for!"
                    ),
                )

    return InputGuardResult(allowed=True, sanitized_query=cleaned)
