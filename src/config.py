"""Configuration loader for Movie Buddy."""

from dataclasses import dataclass
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    base_dir: Path
    groq_api_key: str
    groq_model: str
    groq_temperature: float
    groq_max_tokens: int
    embedding_model: str
    data_xlsx_path: Path
    chroma_dir: Path
    chroma_collection: str
    titles_store_path: Path


def load_settings(env_path: Path | None = None) -> Settings:
    """Load settings from .env (if present) and environment variables."""
    target_env = env_path or (BASE_DIR / ".env")
    load_dotenv(dotenv_path=target_env, override=False)

    return Settings(
        base_dir=BASE_DIR,
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip(),
        groq_temperature=float(os.getenv("GROQ_TEMPERATURE", "0.2")),
        groq_max_tokens=int(os.getenv("GROQ_MAX_TOKENS", "500")),
        embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5").strip(),
        data_xlsx_path=BASE_DIR / os.getenv("DATA_XLSX_PATH", "data/movie_buddy_starter_3000.xlsx"),
        chroma_dir=BASE_DIR / os.getenv("CHROMA_DIR", "data/chroma"),
        chroma_collection=os.getenv("CHROMA_COLLECTION", "movie_buddy_titles").strip(),
        titles_store_path=BASE_DIR / os.getenv("TITLES_STORE_PATH", "data/processed/titles_store.json"),
    )
