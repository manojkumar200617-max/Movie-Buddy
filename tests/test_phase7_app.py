"""Phase 7 end-to-end FastAPI + UI integration tests (sandbox-safe, zero socket hang)."""

from pathlib import Path

from src.app import ChatRequest, app, chat_endpoint, health, init_app_state, serve_ui


def test_app_routes_and_ui_contract() -> None:
    """Verify FastAPI route registration and ui/index.html wiring & footer."""
    paths = {route.path for route in app.routes}
    assert {"/", "/health", "/api/chat"}.issubset(paths)

    init_app_state(app, local_files_only=True)
    assert app.state.retriever._embedder is None, "Embedder must lazy-load on first request"

    ui_response = serve_ui()
    ui_path = Path(ui_response.path)
    assert ui_path.exists()
    html = ui_path.read_text(encoding="utf-8")
    assert "This product uses the TMDB API but is not endorsed or certified by TMDB." in html
    assert "/api/chat" in html
    assert "escapeHtml" in html
    assert "prompt-card" in html
    assert "chat-form" in html

    health_data = health()
    assert health_data == {"status": "ok", "titles_loaded": 3000}


def test_chat_endpoint_end_to_end_valid_guardrail_and_no_match(monkeypatch) -> None:
    """Verify /api/chat connects Phase 6 guardrails, Phase 4 retrieval, and Phase 5 output."""
    init_app_state(app, local_files_only=True)
    assert app.state.retriever._embedder is None, "Embedder must lazy-load on first request"
    # Force deterministic fallback in offline sandbox test so no external network is needed
    monkeypatch.setattr(app.state.generator, "client", None)

    # 1. Valid multi-filter query
    data = chat_endpoint(
        ChatRequest(query="Something light about friendship, Kannada or Hindi, under 2 hours, free to watch")
    )
    assert data["blocked"] is False
    assert data["no_match"] is False
    assert 1 <= len(data["cards"]) <= 5
    assert data["answer"]
    first_card = data["cards"][0]
    assert {
        "title",
        "type",
        "year",
        "language",
        "duration",
        "rating",
        "hook",
        "platform",
        "accessType",
        "checkedDate",
        "tmdbUrl",
        "poster",
    }.issubset(first_card.keys())

    # 2. Guardrail-blocked piracy query
    p_data = chat_endpoint(ChatRequest(query="Give me a torrent link for Iron Man"))
    assert p_data["blocked"] is True
    assert p_data["reason"] == "piracy"
    assert p_data["cards"] == []

    # 3. Zero-match query
    e_data = chat_endpoint(ChatRequest(query="Free to watch movie on Netflix"))
    assert e_data["no_match"] is True
    assert e_data["cards"] == []
    assert len(e_data["relaxation_suggestions"]) >= 1
