"""Upload validation: magic bytes, size limit, extension and corrupt PDFs."""

from app.routes import pdf as pdf_routes

from .conftest import FIXTURE_BYTES


def test_rejects_content_with_wrong_magic_bytes(client):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("disguised.pdf", b"PK\x03\x04 zip payload, not a pdf", "application/pdf")},
    )
    assert response.status_code == 400
    assert "%PDF-" in response.json()["detail"]


def test_rejects_content_shorter_than_magic_bytes(client):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("tiny.pdf", b"%PD", "application/pdf")},
    )
    assert response.status_code == 400
    assert "%PDF-" in response.json()["detail"]


def test_rejects_non_pdf_extension(client):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("notes.txt", FIXTURE_BYTES, "text/plain")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Only PDF files are accepted"


def test_size_limit_still_enforced(client, monkeypatch):
    monkeypatch.setattr(pdf_routes, "MAX_FILE_SIZE", 64)
    monkeypatch.setattr(pdf_routes, "MAX_FILE_SIZE_MB", 0)

    response = client.post(
        "/api/pdf/upload",
        files={"file": ("sample.pdf", FIXTURE_BYTES, "application/pdf")},
    )
    assert response.status_code == 400
    assert "too large" in response.json()["detail"].lower()


def test_rejects_unparseable_pdf(client):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("broken.pdf", b"%PDF-1.4\ngarbage without EOF", "application/pdf")},
    )
    assert response.status_code in (400, 500)
    assert "PDF" in response.json()["detail"]


def test_accepts_real_pdf(client):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("sample.pdf", FIXTURE_BYTES, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["page_count"] == 2
    assert body["status"] == "indexed"
    assert body["doc_id"]


def test_rejected_uploads_leave_no_files(client, upload_dir):
    client.post(
        "/api/pdf/upload",
        files={"file": ("disguised.pdf", b"PK\x03\x04 zip payload", "application/pdf")},
    )
    client.post(
        "/api/pdf/upload",
        files={"file": ("broken.pdf", b"%PDF-1.4\ngarbage without EOF", "application/pdf")},
    )
    leftovers = sorted(p.name for p in upload_dir.iterdir())
    assert leftovers == [], leftovers


def test_successful_upload_creates_persisted_index_artifacts(client, upload_dir):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("sample.pdf", FIXTURE_BYTES, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    doc_id = response.json()["doc_id"]

    assert (upload_dir / f"{doc_id}.pdf").exists()
    assert (upload_dir / f"{doc_id}.faiss").exists()
    assert (upload_dir / f"{doc_id}.pkl").exists()
    assert (upload_dir / f"{doc_id}.txt").exists()


def test_delete_endpoint_removes_upload_and_index_artifacts(client, upload_dir):
    response = client.post(
        "/api/pdf/upload",
        files={"file": ("sample.pdf", FIXTURE_BYTES, "application/pdf")},
    )
    assert response.status_code == 200, response.text
    doc_id = response.json()["doc_id"]

    persisted_files = [
        upload_dir / f"{doc_id}.pdf",
        upload_dir / f"{doc_id}.faiss",
        upload_dir / f"{doc_id}.pkl",
        upload_dir / f"{doc_id}.txt",
    ]
    assert all(path.exists() for path in persisted_files)

    delete_response = client.delete(f"/api/pdf/{doc_id}")

    assert delete_response.status_code == 200, delete_response.text
    assert delete_response.json() == {"status": "deleted", "doc_id": doc_id}
    assert not any(path.exists() for path in persisted_files)