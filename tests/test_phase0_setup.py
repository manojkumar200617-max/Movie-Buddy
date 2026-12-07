"""Phase 0 setup verification tests."""

import importlib.metadata
from pathlib import Path
import sys

from src.config import BASE_DIR, load_settings


def test_python_version_is_3_11() -> None:
    """Verify runtime is Python 3.11."""
    assert sys.version_info[:2] == (3, 11)


def test_required_directories_and_files_exist() -> None:
    """Verify Phase 0 repository structure exists."""
    expected_paths = [
        BASE_DIR / "src",
        BASE_DIR / "src" / "ingest",
        BASE_DIR / "src" / "retrieval",
        BASE_DIR / "src" / "llm",
        BASE_DIR / "src" / "guardrails",
        BASE_DIR / "src" / "ui",
        BASE_DIR / "scripts",
        BASE_DIR / "storage",
        BASE_DIR / "storage" / "chroma_db",
        BASE_DIR / "tests",
        BASE_DIR / "requirements.txt",
        BASE_DIR / ".env.example",
        BASE_DIR / ".gitignore",
        BASE_DIR / "runtime.txt",
    ]
    for path in expected_paths:
        assert path.exists(), f"Missing expected Phase 0 path: {path}"


def test_gitignore_hides_env_and_venv() -> None:
    """Verify .gitignore hides .env and .venv while keeping .env.example."""
    lines = [
        line.strip()
        for line in (BASE_DIR / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert ".env" in lines
    assert "!.env.example" in lines
    assert ".venv/" in lines


def test_env_loads_cleanly(tmp_path: Path, monkeypatch) -> None:
    """Verify python-dotenv loads configuration from a .env file cleanly."""
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("CHROMA_COLLECTION", raising=False)
    sample_env = tmp_path / ".env"
    sample_env.write_text(
        "GROQ_API_KEY=test_placeholder\nGROQ_MODEL=llama-3.1-8b-instant\nCHROMA_COLLECTION=movie_buddy_titles\n",
        encoding="utf-8",
    )
    settings = load_settings(env_path=sample_env)
    assert settings.groq_api_key == "test_placeholder"
    assert settings.groq_model == "llama-3.1-8b-instant"
    assert settings.embedding_model == "BAAI/bge-small-en-v1.5"
    assert settings.chroma_collection == "movie_buddy_titles"


def test_no_heavy_ml_packages_installed() -> None:
    """Ensure PyTorch and sentence-transformers are absent (512 MB RAM constraint)."""
    installed = {dist.metadata["Name"].lower() for dist in importlib.metadata.distributions()}
    assert "torch" not in installed
    assert "sentence-transformers" not in installed


def test_free_dependencies_importable() -> None:
    """Ensure core free dependencies import without errors."""
    import chromadb  # noqa: F401
    import dotenv  # noqa: F401
    import fastapi  # noqa: F401
    import fastembed  # noqa: F401
    import groq  # noqa: F401
    import openpyxl  # noqa: F401
    import pydantic  # noqa: F401
    import uvicorn  # noqa: F401
