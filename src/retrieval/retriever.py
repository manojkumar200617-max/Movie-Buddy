"""Phase 4: Hybrid ChromaDB + Python post-filter retriever (no LLM)."""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import Any

import chromadb
from fastembed import TextEmbedding

from src.ingest.chunker import normalize_title_key
from src.retrieval.query_parser import ParsedQuery, parse_query


def build_chroma_where(parsed: ParsedQuery) -> dict[str, Any] | None:
    """Build a ChromaDB scalar `where` filter for facts, free_to_watch, and runtime_min."""
    clauses: list[dict[str, Any]] = []

    if parsed.languages:
        if len(parsed.languages) == 1:
            clauses.append({"language": parsed.languages[0]})
        else:
            clauses.append({"language": {"$in": parsed.languages}})

    if parsed.media_type:
        clauses.append({"type": parsed.media_type})

    if parsed.era:
        clauses.append({"era": parsed.era})

    if parsed.free_to_watch is True:
        clauses.append({"free_to_watch": True})

    if parsed.max_runtime_min is not None:
        clauses.append({"runtime_min": {"$lte": parsed.max_runtime_min}})

    if parsed.intensity:
        clauses.append({"intensity": parsed.intensity})

    if parsed.strict_family_cert:
        clauses.append({"certification_in": "U"})
    elif parsed.watch_with == "Family":
        clauses.append({"certification_in": {"$ne": "A"}})

    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _dedupe_watch_options(watch_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate (platform_group, access_type, as_of) entries for clean display."""
    seen: set[tuple[str, str, str]] = set()
    deduped: list[dict[str, Any]] = []
    for row in watch_rows:
        key = (row["platform_group"], row["access_type"], row["as_of"])
        if key not in seen:
            seen.add(key)
            deduped.append(
                {
                    "platform_group": row["platform_group"],
                    "access_type": row["access_type"],
                    "as_of": row["as_of"],
                }
            )
    return deduped


def _passes_post_filters(record: dict[str, Any], parsed: ParsedQuery) -> bool:
    """Apply exact Python filters for multi-valued fields not expressible in Chroma `where`."""
    if parsed.platform_groups:
        record_platforms = set(record.get("platform_groups") or [])
        if not record_platforms.intersection(parsed.platform_groups):
            return False

    if parsed.genres:
        record_genres = set(record.get("genres_list") or [])
        if not record_genres.intersection(parsed.genres):
            return False

    if parsed.watch_with:
        watch_list = set(record.get("watch_with_list") or [])
        if parsed.watch_with not in watch_list and "Anyone" not in watch_list:
            return False

    if parsed.avoid_content_notes:
        notes = set(record.get("content_notes_list") or [])
        if notes.intersection(parsed.avoid_content_notes):
            return False

    return True


def _matches_all_filters(record: dict[str, Any], parsed: ParsedQuery) -> bool:
    """Full in-memory filter check used for zero-match relaxation ablation."""
    if parsed.languages and record.get("language") not in parsed.languages:
        return False
    if parsed.media_type and record.get("type") != parsed.media_type:
        return False
    if parsed.era and record.get("era") != parsed.era:
        return False
    if parsed.free_to_watch is True and not record.get("free_to_watch"):
        return False
    if parsed.max_runtime_min is not None:
        rt = record.get("runtime_min")
        if rt is None or rt > parsed.max_runtime_min:
            return False
    if parsed.intensity and record.get("intensity") != parsed.intensity:
        return False
    if parsed.strict_family_cert and record.get("certification_in") != "U":
        return False
    if parsed.watch_with == "Family" and record.get("certification_in") == "A":
        return False
    return _passes_post_filters(record, parsed)


class MovieBuddyRetriever:
    """Local CPU hybrid retriever backed by ChromaDB and FastEmbed ONNX."""

    def __init__(
        self,
        chroma_dir: Path,
        collection_name: str,
        titles_store_path: Path,
        title_index_path: Path,
        embedding_model: str = "BAAI/bge-small-en-v1.5",
        local_files_only: bool = True,
    ) -> None:
        self.titles_store: dict[str, dict[str, Any]] = {
            r["title_id"]: r
            for r in json.loads(titles_store_path.read_text(encoding="utf-8"))
        }
        self.title_index: dict[str, list[str]] = json.loads(
            title_index_path.read_text(encoding="utf-8")
        )
        self.client = chromadb.PersistentClient(path=str(chroma_dir))
        self.collection = self.client.get_collection(name=collection_name)
        self.embedding_model = embedding_model
        self.local_files_only = local_files_only
        self._embedder: TextEmbedding | None = None
        self._embedder_lock = threading.Lock()

    def _get_embedder(self) -> TextEmbedding:
        """Lazy-load FastEmbed ONNX model on first request so the server binds $PORT immediately."""
        if self._embedder is None:
            with self._embedder_lock:
                if self._embedder is None:
                    try:
                        self._embedder = TextEmbedding(
                            model_name=self.embedding_model,
                            local_files_only=True,
                        )
                    except Exception:
                        if self.local_files_only:
                            raise
                        self._embedder = TextEmbedding(model_name=self.embedding_model)
        return self._embedder

    def _resolve_more_like_seed(self, title_query: str) -> str | None:
        """Resolve a 'more like <title>' seed to a dataset title_id if present."""
        key = normalize_title_key(title_query)
        matches = self.title_index.get(key) or self.title_index.get(key.replace(" ", ""))
        return matches[0] if matches else None

    def _suggest_relaxations(self, parsed: ParsedQuery) -> list[str]:
        """Run fast ablation checks to see which single filter unlocks dataset matches."""
        suggestions: list[str] = []
        checks: list[tuple[str, dict[str, Any]]] = []

        if parsed.free_to_watch is True:
            checks.append(("free_to_watch (allow subscription/rent)", {"free_to_watch": None}))
        if parsed.platform_groups:
            checks.append((f"platform ({', '.join(parsed.platform_groups)})", {"platform_groups": []}))
        if parsed.max_runtime_min is not None:
            checks.append((f"runtime (under {parsed.max_runtime_min} min)", {"max_runtime_min": None}))
        if parsed.era:
            checks.append((f"era ({parsed.era})", {"era": None}))
        if parsed.languages:
            checks.append((f"language ({', '.join(parsed.languages)})", {"languages": []}))
        if parsed.intensity:
            checks.append((f"intensity ({parsed.intensity})", {"intensity": None}))

        all_records = self.titles_store.values()
        for label, overrides in checks:
            relaxed = ParsedQuery(**{**parsed.__dict__, **overrides})
            count = sum(1 for r in all_records if _matches_all_filters(r, relaxed))
            if count > 0:
                suggestions.append(f"Relax {label} → unlocks {count} matching title(s)")

        return suggestions

    def retrieve(self, query: str, top_k: int = 5, n_fetch: int = 50) -> dict[str, Any]:
        """Execute hybrid metadata-filtered vector search and return up to top_k scored picks."""
        parsed = parse_query(query)
        if not parsed.raw_query:
            return {
                "query": query,
                "parsed": parsed,
                "picks": [],
                "no_match": True,
                "message": "Please enter a mood, genre, language, or title you are looking for.",
                "relaxation_suggestions": [],
            }

        seed_id: str | None = None
        if parsed.more_like_title:
            seed_id = self._resolve_more_like_seed(parsed.more_like_title)
            if seed_id is not None:
                seed_data = self.collection.get(ids=[seed_id], include=["embeddings"])
                query_vec = seed_data["embeddings"][0]
                if hasattr(query_vec, "tolist"):
                    query_vec = query_vec.tolist()
            else:
                query_vec = next(self._get_embedder().embed([parsed.vibe_text])).tolist()
        else:
            query_vec = next(self._get_embedder().embed([parsed.vibe_text])).tolist()

        chroma_where = build_chroma_where(parsed)
        res = self.collection.query(
            query_embeddings=[query_vec],
            where=chroma_where,
            n_results=n_fetch,
            include=["distances"],
        )

        ids = res["ids"][0] if res.get("ids") else []
        distances = res["distances"][0] if res.get("distances") else []

        scored_picks: list[dict[str, Any]] = []
        for tid, dist in zip(ids, distances):
            if seed_id and tid == seed_id:
                continue
            rec = self.titles_store.get(tid)
            if not rec or not _passes_post_filters(rec, parsed):
                continue

            semantic_score = round(max(0.0, 1.0 - float(dist)), 4)
            rating_norm = (rec.get("rating") or 0.0) / 10.0
            if parsed.hidden_gems:
                pop_penalty = min(0.15, (rec.get("popularity") or 0.0) / 1000.0)
                final_score = round(0.75 * semantic_score + 0.25 * rating_norm - pop_penalty, 4)
            else:
                final_score = round(0.80 * semantic_score + 0.20 * rating_norm, 4)

            scored_picks.append(
                {
                    "title_id": tid,
                    "title": rec["title"],
                    "type": rec["type"],
                    "release_year": rec["release_year"],
                    "language": rec["language"],
                    "runtime_min": rec["runtime_min"],
                    "seasons": rec["seasons"],
                    "episodes": rec["episodes"],
                    "rating": rec["rating"],
                    "certification_in": rec["certification_in"],
                    "intensity": rec["intensity"],
                    "genres": rec["genres"],
                    "hook": rec["hook"],
                    "where_to_watch": _dedupe_watch_options(rec["where_to_watch"]),
                    "tmdb_url": rec["tmdb_url"],
                    "semantic_score": semantic_score,
                    "final_score": final_score,
                }
            )

        scored_picks.sort(key=lambda x: x["final_score"], reverse=True)
        top_picks = scored_picks[:top_k]

        if not top_picks:
            return {
                "query": query,
                "parsed": parsed,
                "picks": [],
                "no_match": True,
                "message": "Nothing in the 3,000-title dataset matches all of those filters together.",
                "relaxation_suggestions": self._suggest_relaxations(parsed),
            }

        return {
            "query": query,
            "parsed": parsed,
            "picks": top_picks,
            "no_match": False,
            "message": None,
            "relaxation_suggestions": [],
        }
