"""Shared fixtures: isolated upload directory, stub embeddings, API client.

The embedding model is replaced by a deterministic char-bag stub so the
suite runs offline and fast; the HuggingFace LLM call is patched per test.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# The app modules read UPLOAD_DIR at import time, so point it at a throwaway
# directory before the first import happens.
os.environ.setdefault("UPLOAD_DIR", tempfile.mkdtemp(prefix="ai-pdf-assistant-tests-"))

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402
from app.routes import pdf as pdf_routes  # noqa: E402
from app.services.vector_store import VectorStoreService  # noqa: E402

FIXTURE_PDF = Path(__file__).resolve().parent / "fixtures" / "sample.pdf"
FIXTURE_BYTES = FIXTURE_PDF.read_bytes()
EMPTY_BYTES = (Path(__file__).resolve().parent / "fixtures" / "empty.pdf").read_bytes()

STUB_ANSWER = "Stub answer: the document discusses photosynthesis and chlorophyll."


class StubEmbeddings:
    """Deterministic bag-of-characters embeddings (no model download)."""

    dim = 16

    def _vec(self, text: str) -> list:
        vec = [0.0] * self.dim
        for ch in text:
            vec[ord(ch) % self.dim] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]

    def __call__(self, text: str) -> list:
        return self._vec(text)

    def embed_documents(self, texts: list) -> list:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list:
        return self._vec(text)


def reset_vector_service(upload_dir: Path) -> VectorStoreService:
    """Create a fresh singleton bound to upload_dir with stub embeddings."""
    VectorStoreService._instance = None
    VectorStoreService._stores.clear()
    VectorStoreService._raw_texts.clear()
    os.environ["UPLOAD_DIR"] = str(upload_dir)
    return VectorStoreService(embeddings=StubEmbeddings())


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    """Per-test upload directory shared by the routes and the vector store."""
    target = tmp_path / "uploads"
    target.mkdir()
    monkeypatch.setattr(pdf_routes, "UPLOAD_DIR", str(target))
    reset_vector_service(target)
    yield target
    VectorStoreService._instance = None
    VectorStoreService._stores.clear()
    VectorStoreService._raw_texts.clear()


@pytest.fixture
def client(upload_dir):
    """TestClient whose lifespan runs against the isolated upload directory."""
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def stub_llm(monkeypatch):
    """Replace the HuggingFace call with a deterministic stub answer."""
    monkeypatch.setattr(
        VectorStoreService, "_call_llm", lambda self, prompt, max_tokens=512: STUB_ANSWER
    )