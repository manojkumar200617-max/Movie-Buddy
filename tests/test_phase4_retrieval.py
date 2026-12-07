"""Phase 4 retrieval and query parser tests (no LLM)."""

from src.config import load_settings
from src.retrieval.query_parser import parse_query
from src.retrieval.retriever import MovieBuddyRetriever


def _make_retriever() -> MovieBuddyRetriever:
    settings = load_settings()
    return MovieBuddyRetriever(
        chroma_dir=settings.chroma_dir,
        collection_name=settings.chroma_collection,
        titles_store_path=settings.titles_store_path,
        title_index_path=settings.base_dir / "data" / "processed" / "title_index.json",
        embedding_model=settings.embedding_model,
        local_files_only=True,
    )


def test_query_parser_extracts_facts_free_and_runtime() -> None:
    """Verify deterministic parser extracts languages, free_to_watch, runtime, and intensity."""
    parsed = parse_query(
        "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"
    )
    assert set(parsed.languages) == {"Kannada", "Hindi"}
    assert parsed.max_runtime_min == 120
    assert parsed.free_to_watch is True
    assert parsed.intensity == "Light"


def test_retriever_multi_filter_returns_valid_picks_with_scores() -> None:
    """Verify multi-filter query returns up to 5 picks satisfying all constraints."""
    retriever = _make_retriever()
    result = retriever.retrieve(
        "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"
    )
    assert result["no_match"] is False
    assert 1 <= len(result["picks"]) <= 5
    for pick in result["picks"]:
        assert pick["language"] in {"Kannada", "Hindi"}
        assert pick["runtime_min"] is not None and pick["runtime_min"] <= 120
        assert pick["intensity"] == "Light"
        assert 0.0 <= pick["semantic_score"] <= 1.0
        assert pick["final_score"] > 0


def test_retriever_more_like_excludes_seed_title() -> None:
    """Verify 'more like <title>' excludes the seed title and returns 5 scored neighbors."""
    retriever = _make_retriever()
    result = retriever.retrieve("more like Iron Man")
    assert result["no_match"] is False
    assert len(result["picks"]) == 5
    assert all(p["title_id"] != "m_1726" for p in result["picks"])


def test_retriever_zero_match_says_nothing_matches_and_suggests_relaxation() -> None:
    """Verify impossible filter combo returns no_match=True with relaxation suggestions."""
    retriever = _make_retriever()
    result = retriever.retrieve("free to watch movie on Netflix")
    assert result["no_match"] is True
    assert result["picks"] == []
    assert "nothing" in result["message"].lower()
    assert len(result["relaxation_suggestions"]) >= 1
