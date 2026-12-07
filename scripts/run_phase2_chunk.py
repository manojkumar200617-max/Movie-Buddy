"""CLI entrypoint for Phase 2: generate canonical chunks into data/processed."""

from __future__ import annotations

import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import load_settings
from src.ingest.chunker import generate_and_save_chunks


def main() -> None:
    """Run Phase 2 chunking and print summary plus two sample chunks."""
    settings = load_settings()
    output_dir = settings.base_dir / "data" / "processed"
    summary = generate_and_save_chunks(settings.titles_store_path, output_dir)

    print("=== Phase 2 Chunking Summary ===")
    print(json.dumps(summary, indent=2))

    chunks = json.loads((output_dir / "chunks.json").read_text(encoding="utf-8"))
    movie_sample = next(c for c in chunks if c["id"].startswith("m_"))
    series_sample = next(c for c in chunks if c["id"].startswith("tv_"))

    print("\n=== Sample Chunk 1 (Movie) ===")
    print(json.dumps(movie_sample, indent=2, ensure_ascii=False))
    print("\n=== Sample Chunk 2 (Series) ===")
    print(json.dumps(series_sample, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
