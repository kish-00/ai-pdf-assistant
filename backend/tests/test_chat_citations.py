"""Chat route returns citations for a known fixture document."""

from .conftest import FIXTURE_BYTES


def _upload_fixture(client) -> str:
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("sample.pdf", FIXTURE_BYTES, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    return response.json()["doc_id"]


def test_ask_returns_citations_for_indexed_document(client, stub_llm):
    doc_id = _upload_fixture(client)

    response = client.post(
        "/api/chat/ask",
        json={"doc_id": doc_id, "question": "What pigment absorbs light?"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer"] == "Stub answer: the document discusses photosynthesis and chlorophyll."
    assert body["doc_id"] == doc_id
    assert body["sources"], "a known document must produce citations"
    assert "Page 2" in body["sources"]
    assert all(source.startswith("Page ") for source in body["sources"])


def test_ask_unknown_document_returns_404(client):
    response = client.post(
        "/api/chat/ask",
        json={"doc_id": "does-not-exist", "question": "anything"},
    )
    assert response.status_code == 404


def test_ask_empty_question_is_rejected(client):
    response = client.post(
        "/api/chat/ask",
        json={"doc_id": "some-doc", "question": "   "},
    )
    assert response.status_code == 400