"""Phase 2 chunking validation tests (covers TC-DATA-08 and Phase 2 exit criteria)."""

import json
import time

from src.config import BASE_DIR
from src.ingest.chunker import normalize_title_key

PROCESSED_DIR = BASE_DIR / "data" / "processed"


def test_chunks_file_count_and_word_bounds() -> None:
    """Verify 3,000 canonical chunks exist and fit well inside BGE's 512-token window."""
    chunks_path = PROCESSED_DIR / "chunks.json"
    assert chunks_path.exists()
    chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
    assert len(chunks) == 3000

    ids = set()
    for chunk in chunks:
        cid = chunk["id"]
        doc = chunk["document"]
        meta = chunk["metadata"]

        assert cid and cid not in ids
        ids.add(cid)
        assert isinstance(doc, str) and len(doc.strip()) > 0
        assert len(doc.split()) < 300, f"Chunk too long for 512-token model: {cid}"
        assert "Mood:" in doc
        assert "Intensity:" in doc

        # TC-DATA-08: ChromaDB scalar metadata only (no None, list, or dict)
        for key, value in meta.items():
            assert value is not None, f"None metadata value for {cid}.{key}"
            assert isinstance(value, (str, int, float, bool)), (
                f"Invalid metadata type for {cid}.{key}: {type(value)}"
            )


def test_title_index_lookup_and_speed() -> None:
    """Verify normalized title index resolves movies/series in < 1 ms."""
    index_path = PROCESSED_DIR / "title_index.json"
    assert index_path.exists()
    title_index = json.loads(index_path.read_text(encoding="utf-8"))

    assert "m_1726" in title_index[normalize_title_key("Iron Man")]
    assert "m_45002" in title_index[normalize_title_key("Chamatkar!")]

    start = time.perf_counter()
    for _ in range(1000):
        _ = title_index.get(normalize_title_key("Avengers: Endgame"))
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert elapsed_ms < 1000, f"1000 lookups took {elapsed_ms:.2f}ms"
