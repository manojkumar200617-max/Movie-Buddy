"""Phase 3: Embed chunks locally with FastEmbed (ONNX CPU) and persist into ChromaDB."""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any

import chromadb
from fastembed import TextEmbedding


def _directory_size_mb(path: Path) -> float:
    """Calculate total size of files under path in megabytes."""
    total_bytes = sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
    return round(total_bytes / (1024 * 1024), 2)


def build_chroma_index(
    chunks_path: Path,
    chroma_dir: Path,
    collection_name: str = "movie_buddy_titles",
    model_name: str = "BAAI/bge-small-en-v1.5",
    embed_batch_size: int = 128,
    upsert_batch_size: int = 250,
) -> dict[str, Any]:
    """Embed all chunks locally via FastEmbed and persist vectors + metadata into ChromaDB."""
    if not chunks_path.exists():
        raise FileNotFoundError(f"Chunks file not found: {chunks_path}")

    start = time.perf_counter()
    chunks: list[dict[str, Any]] = json.loads(chunks_path.read_text(encoding="utf-8"))
    if not chunks:
        raise ValueError("Chunks file is empty; cannot build ChromaDB index.")

    ids = [chunk["id"] for chunk in chunks]
    documents = [chunk["document"] for chunk in chunks]
    metadatas = [chunk["metadata"] for chunk in chunks]

    print(f"Loading FastEmbed ONNX model on CPU: {model_name} ...")
    embedder = TextEmbedding(model_name=model_name)

    print(f"Embedding {len(documents)} chunks in batches of {embed_batch_size} ...")
    vectors = [
        vec.tolist()
        for vec in embedder.embed(documents, batch_size=embed_batch_size)
    ]
    embedding_dim = len(vectors[0]) if vectors else 0

    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))

    existing_names = [
        c.name if hasattr(c, "name") else str(c)
        for c in client.list_collections()
    ]
    if collection_name in existing_names:
        client.delete_collection(name=collection_name)

    collection = client.create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    for idx in range(0, len(ids), upsert_batch_size):
        end = idx + upsert_batch_size
        collection.upsert(
            ids=ids[idx:end],
            embeddings=vectors[idx:end],
            documents=documents[idx:end],
            metadatas=metadatas[idx:end],
        )

    final_count = collection.count()
    elapsed = round(time.perf_counter() - start, 2)
    disk_mb = _directory_size_mb(chroma_dir)

    return {
        "collection_name": collection_name,
        "chroma_dir": str(chroma_dir),
        "model_name": model_name,
        "count": final_count,
        "embedding_dim": embedding_dim,
        "disk_mb": disk_mb,
        "duration_sec": elapsed,
    }
