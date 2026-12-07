"""Phase 7: Lightweight FastAPI server connecting ui/index.html to Movie Buddy."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.config import load_settings
from src.guardrails.input_guard import check_input
from src.guardrails.output_guard import validate_output
from src.llm.groq_client import GroqGenerator
from src.retrieval.retriever import MovieBuddyRetriever


class ChatRequest(BaseModel):
    """Incoming chat/search request payload."""

    query: str = Field(..., min_length=1, max_length=2000)


def _format_card(pick: dict[str, Any], store_record: dict[str, Any]) -> dict[str, Any]:
    """Hydrate a UI movie/series card deterministically from verified dataset records."""
    if pick["type"] == "Series":
        seasons = pick.get("seasons")
        episodes = pick.get("episodes")
        if seasons and episodes:
            duration = f"{seasons} Season{'s' if seasons != 1 else ''} • {episodes} eps"
        elif seasons:
            duration = f"{seasons} Season{'s' if seasons != 1 else ''}"
        elif pick.get("runtime_min"):
            duration = f"{pick['runtime_min']} min/ep"
        else:
            duration = "Series"
    else:
        duration = f"{pick['runtime_min']} min" if pick.get("runtime_min") else "Runtime N/A"

    watch_list = pick.get("where_to_watch") or []
    primary_watch = watch_list[0] if watch_list else {}
    all_platforms = ", ".join(
        dict.fromkeys(w["platform_group"] for w in watch_list[:3])
    ) or "Check TMDB"

    poster = store_record.get("poster_url") or (
        f"https://placehold.co/640x400/1e293b/e2e8f0?text={pick['title'].replace(' ', '+')}"
    )

    return {
        "title_id": pick["title_id"],
        "title": pick["title"],
        "type": pick["type"],
        "cert": pick.get("certification_in") or "Unknown",
        "rating": pick.get("rating") if pick.get("rating") is not None else "N/A",
        "year": pick.get("release_year") or "",
        "language": pick.get("language") or "",
        "duration": duration,
        "hook": pick.get("hook") or "",
        "vibeReason": (
            f"Matches your vibe & filters ({pick.get('genres') or 'Curated pick'}, "
            f"Intensity: {pick.get('intensity') or 'Medium'})."
        ),
        "platform": all_platforms,
        "accessType": primary_watch.get("access_type", "Subscription"),
        "checkedDate": primary_watch.get("as_of", "2026-11-21"),
        "tmdbUrl": pick.get("tmdb_url") or "#",
        "poster": poster,
    }


def init_app_state(app_instance: FastAPI, local_files_only: bool = False) -> None:
    """Initialize settings, retriever, and Groq generator on app.state."""
    settings = load_settings()
    app_instance.state.settings = settings
    app_instance.state.retriever = MovieBuddyRetriever(
        chroma_dir=settings.chroma_dir,
        collection_name=settings.chroma_collection,
        titles_store_path=settings.titles_store_path,
        title_index_path=settings.base_dir / "data" / "processed" / "title_index.json",
        embedding_model=settings.embedding_model,
        local_files_only=local_files_only,
    )
    app_instance.state.generator = GroqGenerator.from_settings(settings)


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    """Load FastEmbed ONNX, ChromaDB, and Groq client once at startup."""
    init_app_state(app_instance, local_files_only=False)
    yield


app = FastAPI(title="Movie Buddy", lifespan=lifespan)


@app.get("/")
def serve_ui() -> FileResponse:
    """Serve the Movie Buddy UI."""
    settings = app.state.settings
    return FileResponse(settings.base_dir / "ui" / "index.html")


@app.get("/health")
def health() -> dict[str, Any]:
    """Lightweight health check for Render."""
    retriever: MovieBuddyRetriever = app.state.retriever
    return {"status": "ok", "titles_loaded": len(retriever.titles_store)}


@app.post("/api/chat")
def chat_endpoint(payload: ChatRequest) -> dict[str, Any]:
    """Run Phase 6 pre-guard -> Phase 4 retrieval -> Phase 5 Groq -> Phase 6 post-guard."""
    guard_in = check_input(payload.query)
    if not guard_in.allowed:
        return {
            "blocked": True,
            "reason": guard_in.reason,
            "answer": guard_in.safe_message,
            "cards": [],
            "no_match": False,
            "relaxation_suggestions": [],
        }

    retriever: MovieBuddyRetriever = app.state.retriever
    generator: GroqGenerator = app.state.generator

    retrieval_result = retriever.retrieve(guard_in.sanitized_query, top_k=5)
    gen_result = generator.generate(guard_in.sanitized_query, retrieval_result)
    guard_out = validate_output(gen_result["answer"], retrieval_result)

    cards = [
        _format_card(pick, retriever.titles_store.get(pick["title_id"], {}))
        for pick in guard_out.verified_picks
    ]

    return {
        "blocked": False,
        "answer": guard_out.answer,
        "cards": cards,
        "no_match": retrieval_result.get("no_match", False),
        "relaxation_suggestions": retrieval_result.get("relaxation_suggestions", []),
        "model": gen_result.get("model"),
    }
