"""PDF text extraction and chunking on the small fixture PDF."""

from app.routes.pdf import extract_text_from_pdf

from .conftest import EMPTY_BYTES, FIXTURE_PDF, reset_vector_service


def test_extraction_marks_pages_and_keeps_text():
    text = extract_text_from_pdf(str(FIXTURE_PDF))

    assert text.startswith("--- Page 1 ---")
    assert "--- Page 2 ---" in text
    assert "Photosynthesis" in text
    assert "Chlorophyll" in text
    assert len(text) > 1000


def test_chunking_splits_into_bounded_chunks(upload_dir):
    service = reset_vector_service(upload_dir)
    text = extract_text_from_pdf(str(FIXTURE_PDF))

    chunks = service._text_splitter.split_text(text)

    assert len(chunks) >= 4, "a >1000 char document must produce several chunks"
    assert max(len(chunk) for chunk in chunks) <= 1000


def test_index_document_records_page_and_doc_metadata(upload_dir):
    service = reset_vector_service(upload_dir)
    text = extract_text_from_pdf(str(FIXTURE_PDF))

    service.index_document("fixture-doc", text)

    documents = list(service._stores["fixture-doc"].docstore._dict.values())
    assert documents
    assert {"1", "2"} <= {doc.metadata["page"] for doc in documents}
    assert all(doc.metadata["doc_id"] == "fixture-doc" for doc in documents)
    assert any("Chlorophyll" in doc.page_content for doc in documents)
    assert any("Photosynthesis" in doc.page_content for doc in documents)


def test_pdf_without_extractable_text_is_rejected(client):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("empty.pdf", EMPTY_BYTES, "application/pdf")},
    )
    assert response.status_code == 400
    assert "Could not extract text" in response.json()["detail"]