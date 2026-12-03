"""Vector store save/load round-trip across a simulated backend restart."""

import os

from app.services.vector_store import VectorStoreService

from .conftest import StubEmbeddings, reset_vector_service

DOC_TEXT = (
    "--- Page 1 ---\nPhotosynthesis converts light energy into chemical energy.\n\n"
    "--- Page 2 ---\nChlorophyll is the green pigment that absorbs light."
)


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


def test_remove_document_deletes_persisted_files(upload_dir):
    service = VectorStoreService()
    service.index_document("doc-1", DOC_TEXT)
    assert (upload_dir / "doc-1.faiss").exists()

    service.remove_document("doc-1")

    assert not (upload_dir / "doc-1.faiss").exists()
    assert not (upload_dir / "doc-1.pkl").exists()
    assert not (upload_dir / "doc-1.txt").exists()
    assert "doc-1" not in VectorStoreService._stores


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