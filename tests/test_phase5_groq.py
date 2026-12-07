"""Phase 5 Groq prompt and generator unit tests (offline-safe)."""

from src.llm.groq_client import GroqGenerator, format_deterministic_fallback
from src.llm.prompts import SYSTEM_PROMPT, build_user_prompt


def test_system_prompt_contains_core_grounding_rules() -> None:
    """Verify system prompt enforces dataset-only, no-match, no-spoilers, and anti-piracy."""
    assert "RETRIEVED_PICKS" in SYSTEM_PROMPT
    assert "no_match" in SYSTEM_PROMPT
    assert "NO SPOILERS" in SYSTEM_PROMPT
    assert "NO PIRACY" in SYSTEM_PROMPT
    assert "as_of" in SYSTEM_PROMPT


def test_build_user_prompt_handles_no_match_and_picks() -> None:
    """Verify prompt builder serializes both no-match and pick payloads cleanly."""
    no_match_prompt = build_user_prompt(
        "free movie on Netflix",
        {
            "no_match": True,
            "message": "Nothing in the 3,000-title dataset matches.",
            "relaxation_suggestions": ["Relax free_to_watch"],
        },
    )
    assert '"no_match": true' in no_match_prompt
    assert "Relax free_to_watch" in no_match_prompt

    picks_prompt = build_user_prompt(
        "Hindi friendship",
        {
            "no_match": False,
            "picks": [
                {
                    "title_id": "m_596650",
                    "title": "Chhichhore",
                    "type": "Movie",
                    "release_year": 2019,
                    "language": "Hindi",
                    "runtime_min": 143,
                    "rating": 8.0,
                    "certification_in": "U",
                    "hook": "A tragic incident forces Anirudh to reminisce.",
                    "where_to_watch": [
                        {
                            "platform_group": "JioHotstar",
                            "access_type": "Free with ads",
                            "as_of": "2026-11-21",
                        }
                    ],
                    "tmdb_url": "https://www.themoviedb.org/movie/596650",
                }
            ],
        },
    )
    assert "Chhichhore" in picks_prompt
    assert "JioHotstar" in picks_prompt


def test_groq_generator_falls_back_cleanly_without_api_key() -> None:
    """Verify deterministic fallback renders grounded picks when API key is empty."""
    gen = GroqGenerator(api_key="", model="openai/gpt-oss-20b", temperature=0.2, max_tokens=500)
    res = gen.generate(
        "Hindi friendship",
        {
            "no_match": False,
            "picks": [
                {
                    "title_id": "m_596650",
                    "title": "Chhichhore",
                    "type": "Movie",
                    "release_year": 2019,
                    "language": "Hindi",
                    "runtime_min": 143,
                    "rating": 8.0,
                    "certification_in": "U",
                    "hook": "A tragic incident forces Anirudh to reminisce.",
                    "where_to_watch": [
                        {
                            "platform_group": "JioHotstar",
                            "access_type": "Free with ads",
                            "as_of": "2026-11-21",
                        }
                    ],
                    "tmdb_url": "https://www.themoviedb.org/movie/596650",
                }
            ],
        },
    )
    assert res["used_fallback"] is True
    assert "Chhichhore" in res["answer"]
    assert "2026-11-21" in res["answer"]
    assert format_deterministic_fallback({"no_match": True, "message": "No match."}) == "No match."
