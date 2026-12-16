"""Vector store save/load round-trip across a simulated backend restart."""

import os
from collections import Counter

from app.services.vector_store import VectorStoreService

from .conftest import StubEmbeddings, reset_vector_service

DOC_TEXT = (
    "--- Page 1 ---\nPhotosynthesis converts light energy into chemical energy.\n\n"
    "--- Page 2 ---\nChlorophyll is the green pigment that absorbs light."
)
QUESTION = "What pigment absorbs light?"


def _simulate_restart(upload_dir) -> VectorStoreService:
    """Drop the in-memory singleton and rebuild it, like a fresh process."""
    VectorStoreService._instance = None
    VectorStoreService._stores.clear()
    VectorStoreService._raw_texts.clear()
    os.environ["UPLOAD_DIR"] = str(upload_dir)
    return VectorStoreService(embeddings=StubEmbeddings())


def test_documents_survive_restart(upload_dir, tmp_path):
    service = VectorStoreService()
    service.index_document("doc-1", DOC_TEXT)

    assert (upload_dir / "doc-1.faiss").exists()
    assert (upload_dir / "doc-1.pkl").exists()
    assert (upload_dir / "doc-1.txt").exists()
    assert (upload_dir / "doc-1.txt").read_text() == DOC_TEXT

    original_ntotal = service._stores["doc-1"].index.ntotal
    assert original_ntotal > 0

    restarted = _simulate_restart(upload_dir)

    assert "doc-1" in restarted._stores
    assert restarted._raw_texts["doc-1"] == DOC_TEXT
    assert restarted._stores["doc-1"].index.ntotal == original_ntotal


def test_index_metadata_survives_restart(upload_dir):
    VectorStoreService().index_document("doc-1", DOC_TEXT)

    restarted = _simulate_restart(upload_dir)

    hits = restarted._stores["doc-1"].similarity_search("chlorophyll absorbs light", k=4)
    assert hits, "reloaded index must answer similarity search"
    assert hits[0].metadata["doc_id"] == "doc-1"
    assert hits[0].metadata["page"] == "1"
    assert "Chlorophyll" in hits[0].page_content


def _chunk_snapshot(vectorstore) -> Counter:
    documents = vectorstore.docstore._dict.values()
    return Counter(
        (doc.page_content, doc.metadata["page"], doc.metadata["doc_id"])
        for doc in documents
    )


def _hit_snapshot(hits) -> Counter:
    return Counter(
        (hit.page_content, hit.metadata["page"], hit.metadata["doc_id"])
        for hit in hits
    )


def test_query_results_survive_restart_with_same_chunks_and_sources(
    upload_dir, stub_llm
):
    service = VectorStoreService()
    service.index_document("doc-1", DOC_TEXT)

    before_chunks = _chunk_snapshot(service._stores["doc-1"])
    before_hits = service._stores["doc-1"].similarity_search(QUESTION, k=4)
    before_result = service.query_document("doc-1", QUESTION)
    before_chunk_snapshot = _hit_snapshot(before_hits)
    before_sources = set(before_result["sources"])

    restarted = _simulate_restart(upload_dir)

    after_chunks = _chunk_snapshot(restarted._stores["doc-1"])
    after_hits = restarted._stores["doc-1"].similarity_search(QUESTION, k=4)
    after_result = restarted.query_document("doc-1", QUESTION)
    after_chunk_snapshot = _hit_snapshot(after_hits)
    after_sources = set(after_result["sources"])

    assert before_chunks, "the pre-restart index must contain chunks"
    assert after_chunks == before_chunks
    assert after_chunk_snapshot == before_chunk_snapshot
    assert after_sources == before_sources
    assert after_result["answer"] == before_result["answer"]
    assert after_sources, "the reloaded document must still produce sources"


def test_remove_document_deletes_persisted_files(upload_dir):
    service = VectorStoreService()
    service.index_document("doc-1", DOC_TEXT)
    assert (upload_dir / "doc-1.faiss").exists()

    service.remove_document("doc-1")

    assert not (upload_dir / "doc-1.faiss").exists()
    assert not (upload_dir / "doc-1.pkl").exists()
    assert not (upload_dir / "doc-1.txt").exists()
    assert "doc-1" not in VectorStoreService._stores


def test_query_unknown_document_returns_none(upload_dir):
    service = VectorStoreService()

    assert service.query_document("does-not-exist", QUESTION) is None


def test_corrupt_index_file_is_skipped_on_startup(upload_dir):
    VectorStoreService().index_document("doc-1", DOC_TEXT)
    (upload_dir / "doc-1.faiss").write_bytes(b"not a faiss index")

    restarted = _simulate_restart(upload_dir)

    assert "doc-1" not in restarted._stores
    assert restarted._raw_texts == {}


def test_missing_upload_directory_is_created(upload_dir, tmp_path):
    fresh = tmp_path / "does-not-exist-yet"
    os.environ["UPLOAD_DIR"] = str(fresh)

    restarted = reset_vector_service(fresh)

    assert fresh.is_dir()
    assert restarted._stores == {}