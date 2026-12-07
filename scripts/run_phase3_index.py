"""CLI entrypoint for Phase 3: embed chunks and persist ChromaDB inside data/chroma."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import chromadb
from fastembed import TextEmbedding

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import load_settings
from src.ingest.build_chroma import build_chroma_index


def main() -> None:
    """Build persistent ChromaDB index at data/chroma and run a sample query."""
    settings = load_settings()
    chunks_path = settings.base_dir / "data" / "processed" / "chunks.json"
    summary = build_chroma_index(
        chunks_path=chunks_path,
        chroma_dir=settings.chroma_dir,
        collection_name=settings.chroma_collection,
        model_name=settings.embedding_model,
    )

    print("=== Phase 3 ChromaDB Build Summary ===")
    print(json.dumps(summary, indent=2))

    # Reload from fresh PersistentClient to verify persistence
    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    collection = client.get_collection(name=settings.chroma_collection)
    embedder = TextEmbedding(model_name=settings.embedding_model)
    query_vec = next(embedder.embed(["lighthearted college friendship film"])).tolist()
    results = collection.query(
        query_embeddings=[query_vec],
        where={"$and": [{"language": "Hindi"}, {"free_to_watch": True}]},
        n_results=3,
        include=["metadatas", "distances"],
    )

    print("\n=== Sample Reload Query (Hindi + free_to_watch, vibe='lighthearted college friendship') ===")
    for tid, meta, dist in zip(
        results["ids"][0], results["metadatas"][0], results["distances"][0]
    ):
        print(
            f"- {tid}: {meta['title']} ({meta['release_year']}, {meta['language']}, "
            f"cert={meta['certification_in']}, platforms={meta['platform_groups']}) | dist={dist:.4f}"
        )


if __name__ == "__main__":
    main()
