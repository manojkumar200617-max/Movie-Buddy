"""Phase 2: Build 1 enriched canonical chunk per title and a normalized title index."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re
from typing import Any

ChromaScalar = str | int | float | bool

SCALAR_FIELDS = (
    "title_id",
    "type",
    "title",
    "language",
    "industry",
    "release_year",
    "era",
    "runtime_min",
    "length_bucket",
    "seasons",
    "episodes",
    "binge_hours",
    "status",
    "certification_in",
    "intensity",
    "free_to_watch",
    "rating",
    "vote_count",
    "popularity",
    "director_or_creator",
    "top_cast",
    "data_as_of",
)

TAG_STRING_FIELDS = (
    "genres",
    "mood",
    "themes",
    "watch_with",
    "content_notes",
)


def normalize_title_key(text: str) -> str:
    """Lowercase and strip punctuation/extra spaces for resilient title lookup."""
    cleaned = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
    return cleaned


def build_enriched_document(record: dict[str, Any]) -> str:
    """Build 1 canonical retrieval document per title from search_text + vibe cues."""
    base_text = (record.get("search_text") or "").strip()
    suffix_parts: list[str] = []

    enrichment_fields = (
        ("Industry", record.get("industry")),
        ("Mood", record.get("mood")),
        ("Themes", record.get("themes")),
        ("Intensity", record.get("intensity")),
        ("Watch with", record.get("watch_with")),
        ("Director/Creator", record.get("director_or_creator")),
        ("Cast", record.get("top_cast")),
    )
    for label, value in enrichment_fields:
        if value:
            suffix_parts.append(f"{label}: {value}.")

    if not suffix_parts:
        return base_text
    return f"{base_text} {' '.join(suffix_parts)}"


def build_chroma_metadata(record: dict[str, Any]) -> dict[str, ChromaScalar]:
    """Build a ChromaDB-compatible flat scalar metadata dict (no None, lists, or dicts)."""
    metadata: dict[str, ChromaScalar] = {}

    for field in SCALAR_FIELDS:
        value = record.get(field)
        if value is not None:
            metadata[field] = value

    for field in TAG_STRING_FIELDS:
        value = record.get(field)
        metadata[field] = value if isinstance(value, str) else ""

    metadata["platform_groups"] = ", ".join(record.get("platform_groups") or [])
    metadata["access_types"] = ", ".join(record.get("access_types") or [])
    return metadata


def build_title_index(titles_store: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Map normalized English/original titles (and compact forms) to title_id lists."""
    index: dict[str, list[str]] = defaultdict(list)

    for record in titles_store:
        title_id = record["title_id"]
        for raw_name in (record.get("title"), record.get("original_title")):
            if not raw_name:
                continue
            norm = normalize_title_key(raw_name)
            if norm and title_id not in index[norm]:
                index[norm].append(title_id)
            compact = norm.replace(" ", "")
            if compact and compact != norm and title_id not in index[compact]:
                index[compact].append(title_id)

    return dict(index)


def build_chunks(
    titles_store: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, list[str]], dict[str, Any]]:
    """Generate 3,000 canonical chunks, normalized title index, and length stats."""
    chunks: list[dict[str, Any]] = []
    word_counts: list[int] = []
    char_counts: list[int] = []

    for record in titles_store:
        doc = build_enriched_document(record)
        meta = build_chroma_metadata(record)
        chunks.append(
            {
                "id": record["title_id"],
                "document": doc,
                "metadata": meta,
            }
        )
        word_counts.append(len(doc.split()))
        char_counts.append(len(doc))

    title_index = build_title_index(titles_store)
    summary = {
        "total_chunks": len(chunks),
        "title_index_keys": len(title_index),
        "word_count_stats": {
            "min": min(word_counts) if word_counts else 0,
            "avg": round(sum(word_counts) / len(word_counts), 2) if word_counts else 0,
            "max": max(word_counts) if word_counts else 0,
        },
        "char_count_stats": {
            "min": min(char_counts) if char_counts else 0,
            "avg": round(sum(char_counts) / len(char_counts), 2) if char_counts else 0,
            "max": max(char_counts) if char_counts else 0,
        },
    }
    return chunks, title_index, summary


def generate_and_save_chunks(titles_store_path: Path, output_dir: Path) -> dict[str, Any]:
    """Read cleaned titles_store.json and save Phase 2 chunking artifacts to output_dir."""
    if not titles_store_path.exists():
        raise FileNotFoundError(f"Cleaned titles store not found: {titles_store_path}")

    titles_store = json.loads(titles_store_path.read_text(encoding="utf-8"))
    chunks, title_index, summary = build_chunks(titles_store)

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "chunks.json").write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / "title_index.json").write_text(
        json.dumps(title_index, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output_dir / "chunking_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary
