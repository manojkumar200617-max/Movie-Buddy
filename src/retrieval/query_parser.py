"""Phase 4: Deterministic natural-language query parser (no LLM)."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

LANGUAGE_ALIASES: dict[str, str] = {
    "english": "English",
    "hollywood": "English",
    "hindi": "Hindi",
    "bollywood": "Hindi",
    "kannada": "Kannada",
    "sandalwood": "Kannada",
    "tamil": "Tamil",
    "kollywood": "Tamil",
    "telugu": "Telugu",
    "tollywood": "Telugu",
    "malayalam": "Malayalam",
    "mollywood": "Malayalam",
    "korean": "Korean",
    "kdrama": "Korean",
    "k-drama": "Korean",
    "japanese": "Japanese",
    "anime": "Japanese",
    "spanish": "Spanish",
    "french": "French",
}

PLATFORM_ALIASES: dict[str, str] = {
    "netflix": "Netflix",
    "amazon prime": "Amazon Prime Video",
    "prime video": "Amazon Prime Video",
    "prime": "Amazon Prime Video",
    "jiohotstar": "JioHotstar",
    "hotstar": "JioHotstar",
    "disney+": "JioHotstar",
    "zee5": "ZEE5",
    "sonyliv": "SonyLIV",
    "sony liv": "SonyLIV",
    "mx player": "MX Player",
    "youtube": "YouTube",
    "aha": "aha",
    "sun nxt": "Sun NXT",
    "mubi": "MUBI",
    "crunchyroll": "Crunchyroll",
    "apple tv": "Apple TV",
    "lionsgate": "Lionsgate Play",
    "manoramamax": "ManoramaMAX",
    "shemaroome": "ShemarooMe",
}

GENRE_KEYWORDS: tuple[str, ...] = (
    "Action",
    "Adventure",
    "Animation",
    "Comedy",
    "Crime",
    "Documentary",
    "Drama",
    "Family",
    "Fantasy",
    "History",
    "Horror",
    "Music",
    "Mystery",
    "Romance",
    "Science Fiction",
    "Thriller",
    "War",
    "Western",
)

AVOID_CONTENT_ALIASES: dict[str, str] = {
    "gore": "Gore",
    "violence": "Violence",
    "violent": "Violence",
    "sexual": "Sexual content",
    "nudity": "Sexual content",
    "drugs": "Drugs",
    "suicide": "Suicide or self harm",
    "self harm": "Suicide or self harm",
    "self-harm": "Suicide or self harm",
    "strong language": "Strong language",
}


@dataclass
class ParsedQuery:
    """Structured filters and vibe text extracted deterministically from a user query."""

    raw_query: str
    vibe_text: str
    languages: list[str] = field(default_factory=list)
    media_type: str | None = None
    era: str | None = None
    max_runtime_min: int | None = None
    free_to_watch: bool | None = None
    intensity: str | None = None
    strict_family_cert: bool = False
    platform_groups: list[str] = field(default_factory=list)
    genres: list[str] = field(default_factory=list)
    watch_with: str | None = None
    avoid_content_notes: list[str] = field(default_factory=list)
    more_like_title: str | None = None
    hidden_gems: bool = False


def parse_query(query: str) -> ParsedQuery:
    """Parse a natural-language request into Chroma/Python filters and vibe text."""
    raw = query.strip()
    lower = raw.lower()
    parsed = ParsedQuery(raw_query=raw, vibe_text=raw)

    # 1. "More like <title>" detection
    more_like_match = re.search(
        r"(?:more like|similar to|movies like|series like|shows like|like)\s+[\"']?([^\"',.?]+)[\"']?",
        lower,
    )
    if more_like_match:
        candidate = more_like_match.group(1).strip()
        if candidate and candidate not in {"this", "that", "it"}:
            parsed.more_like_title = candidate

    # 2. Languages (supports multi-language OR like "Kannada or Hindi")
    langs: list[str] = []
    for alias, canonical in LANGUAGE_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", lower) and canonical not in langs:
            langs.append(canonical)
    parsed.languages = langs

    # 3. Format: Movie vs Series
    if re.search(r"\b(series|tv show|tv series|web series|shows|binge)\b", lower):
        parsed.media_type = "Series"
    elif re.search(r"\b(movie|movies|film|films)\b", lower):
        parsed.media_type = "Movie"

    # 4. Era (e.g. "90s", "1990s", "2010s")
    era_match = re.search(r"\b(19\d0s|20[0-2]0s|\d0s)\b", lower)
    if era_match:
        era_token = era_match.group(1)
        if len(era_token) == 3:
            prefix = "19" if era_token[0] in {"3", "4", "5", "6", "7", "8", "9"} else "20"
            era_token = prefix + era_token
        parsed.era = era_token

    # 5. Runtime (e.g. "under 2 hours", "under 90 min", "less than 1.5 hrs")
    hr_match = re.search(r"(?:under|less than|below|within|<)\s*(\d+(?:\.\d+)?)\s*(?:hr|hrs|hour|hours)\b", lower)
    min_match = re.search(r"(?:under|less than|below|within|<)\s*(\d+)\s*(?:min|mins|minute|minutes)\b", lower)
    if hr_match:
        parsed.max_runtime_min = int(round(float(hr_match.group(1)) * 60))
    elif min_match:
        parsed.max_runtime_min = int(min_match.group(1))

    # 6. Free to watch
    if re.search(r"\b(free to watch|free|without subscription|no subscription)\b", lower):
        parsed.free_to_watch = True

    # 7. Intensity
    if re.search(r"\b(light|lighthearted|light-hearted|chill|easygoing)\b", lower):
        parsed.intensity = "Light"
    elif re.search(r"\b(heavy|intense|brutal|gritty)\b", lower):
        parsed.intensity = "Heavy"

    # 8. Strict U-certificate safety
    if re.search(r"\b(u-rated|u rated|strictly u|only u)\b", lower):
        parsed.strict_family_cert = True

    # 9. Platforms
    platforms: list[str] = []
    for alias, canonical in PLATFORM_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", lower) and canonical not in platforms:
            platforms.append(canonical)
    parsed.platform_groups = platforms

    # 10. Genres
    genres: list[str] = []
    for genre in GENRE_KEYWORDS:
        if re.search(rf"\b{re.escape(genre.lower())}\b", lower):
            genres.append(genre)
    if "sci-fi" in lower or "scifi" in lower:
        if "Science Fiction" not in genres:
            genres.append("Science Fiction")
    parsed.genres = genres

    # 11. Watch with
    for ctx in ("Family", "Friends", "Date", "Alone"):
        if re.search(rf"\b{ctx.lower()}\b", lower):
            parsed.watch_with = ctx
            break

    # 12. Content to avoid
    avoid: list[str] = []
    for phrase, note in AVOID_CONTENT_ALIASES.items():
        if re.search(rf"\b(?:no|avoid|without)\s+{re.escape(phrase)}\b", lower) and note not in avoid:
            avoid.append(note)
    parsed.avoid_content_notes = avoid

    # 13. Hidden gems
    if re.search(r"\b(hidden gem|hidden gems|underrated)\b", lower):
        parsed.hidden_gems = True

    return parsed
