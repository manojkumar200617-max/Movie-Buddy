"""Phase 3 ChromaDB and FastEmbed persistence validation tests."""

import chromadb
from fastembed import TextEmbedding

from src.config import load_settings


def test_chroma_collection_exists_with_3000_records() -> None:
    """Verify data/chroma exists, persists 3,000 chunks, and stores 384-dim embeddings."""
    settings = load_settings()
    assert settings.chroma_dir.exists(), f"Missing Chroma dir: {settings.chroma_dir}"

    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    collection = client.get_collection(name=settings.chroma_collection)
    assert collection.count() == 3000

    sample = collection.get(
        ids=["m_1726", "tv_1434"],
        include=["embeddings", "documents", "metadatas"],
    )
    assert len(sample["ids"]) == 2
    assert len(sample["embeddings"][0]) == 384
    assert sample["metadatas"][0]["title"] == "Iron Man"
    assert sample["metadatas"][1]["type"] == "Series"


def test_chroma_vibe_and_metadata_query_works_locally() -> None:
    """Verify FastEmbed ONNX CPU query + Chroma metadata filter works from disk."""
    settings = load_settings()
    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    collection = client.get_collection(name=settings.chroma_collection)

    embedder = TextEmbedding(model_name=settings.embedding_model)
    query_vec = next(embedder.embed(["light feel good friendship"])).tolist()
    results = collection.query(
        query_embeddings=[query_vec],
        where={"$and": [{"language": "Kannada"}, {"type": "Movie"}]},
        n_results=5,
        include=["metadatas", "distances"],
    )

    assert len(results["ids"][0]) == 5
    for meta in results["metadatas"][0]:
        assert meta["language"] == "Kannada"
        assert meta["type"] == "Movie"
