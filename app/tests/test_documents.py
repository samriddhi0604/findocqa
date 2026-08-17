"""Tests for auth + document upload/list/delete endpoints."""


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_register_returns_api_key(client):
    resp = client.post("/auth/register", json={"email": "alice@example.com"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "alice@example.com"
    assert len(body["api_key"]) > 20


def test_register_duplicate_email_rejected(client):
    client.post("/auth/register", json={"email": "dup@example.com"})
    resp = client.post("/auth/register", json={"email": "dup@example.com"})
    assert resp.status_code == 409


def test_endpoints_require_api_key(client):
    resp = client.get("/documents")
    assert resp.status_code == 401


def test_endpoints_reject_invalid_api_key(client):
    resp = client.get("/documents", headers={"X-API-Key": "not-a-real-key"})
    assert resp.status_code == 401


def test_upload_list_and_delete_document(client, auth_headers, sample_pdf_bytes):
    # Upload
    resp = client.post(
        "/documents/upload",
        headers=auth_headers,
        files={"file": ("earnings.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 201, resp.text
    doc = resp.json()
    assert doc["filename"] == "earnings.pdf"
    assert doc["num_chunks"] >= 1
    document_id = doc["id"]

    # List
    resp = client.get("/documents", headers=auth_headers)
    assert resp.status_code == 200
    docs = resp.json()["documents"]
    assert any(d["id"] == document_id for d in docs)

    # Delete
    resp = client.delete(f"/documents/{document_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json() == {"id": document_id, "deleted": True}

    # Confirm it's gone
    resp = client.get("/documents", headers=auth_headers)
    assert all(d["id"] != document_id for d in resp.json()["documents"])


def test_upload_rejects_non_pdf(client, auth_headers):
    resp = client.post(
        "/documents/upload",
        headers=auth_headers,
        files={"file": ("notes.txt", b"just some text", "text/plain")},
    )
    assert resp.status_code == 400


def test_documents_are_scoped_per_user(client, auth_headers, sample_pdf_bytes):
    client.post(
        "/documents/upload",
        headers=auth_headers,
        files={"file": ("earnings.pdf", sample_pdf_bytes, "application/pdf")},
    )

    other_resp = client.post("/auth/register", json={"email": "bob@example.com"})
    other_headers = {"X-API-Key": other_resp.json()["api_key"]}

    resp = client.get("/documents", headers=other_headers)
    assert resp.status_code == 200
    assert resp.json()["documents"] == []


def test_delete_nonexistent_document_returns_404(client, auth_headers):
    resp = client.delete("/documents/999999", headers=auth_headers)
    assert resp.status_code == 404
