"""Tests for the /query endpoint and query logging."""
from app.tests.conftest import FAKE_ANSWER


def _upload_sample_doc(client, auth_headers, sample_pdf_bytes) -> int:
    resp = client.post(
        "/documents/upload",
        headers=auth_headers,
        files={"file": ("earnings.pdf", sample_pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_query_returns_answer_with_sources_and_latency(client, auth_headers, sample_pdf_bytes):
    document_id = _upload_sample_doc(client, auth_headers, sample_pdf_bytes)

    resp = client.post(
        "/query",
        headers=auth_headers,
        json={"document_id": document_id, "question": "What was total revenue?"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["document_id"] == document_id
    assert body["answer"] == FAKE_ANSWER
    assert body["latency_ms"] >= 0
    assert len(body["sources"]) >= 1
    assert "text" in body["sources"][0]


def test_query_requires_valid_api_key(client, sample_pdf_bytes):
    resp = client.post("/query", json={"document_id": 1, "question": "Anything?"})
    assert resp.status_code == 401


def test_query_against_missing_document_returns_404(client, auth_headers):
    resp = client.post(
        "/query",
        headers=auth_headers,
        json={"document_id": 999999, "question": "Anything?"},
    )
    assert resp.status_code == 404


def test_query_against_other_users_document_returns_404(client, auth_headers, sample_pdf_bytes):
    document_id = _upload_sample_doc(client, auth_headers, sample_pdf_bytes)

    other_resp = client.post("/auth/register", json={"email": "carol@example.com"})
    other_headers = {"X-API-Key": other_resp.json()["api_key"]}

    resp = client.post(
        "/query",
        headers=other_headers,
        json={"document_id": document_id, "question": "Anything?"},
    )
    assert resp.status_code == 404


def test_empty_question_is_rejected(client, auth_headers, sample_pdf_bytes):
    document_id = _upload_sample_doc(client, auth_headers, sample_pdf_bytes)

    resp = client.post(
        "/query",
        headers=auth_headers,
        json={"document_id": document_id, "question": ""},
    )
    assert resp.status_code == 422
