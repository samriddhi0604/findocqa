"""Shared pytest fixtures.

Sets up an isolated temp directory for the SQLite DB, Chroma persistence,
and uploaded files *before* the app is imported, so tests never touch the
real project files. AI calls are monkeypatched to deterministic fakes so
the suite runs with no network access and no OPENAI_API_KEY required.
"""
import os
import tempfile

_TEST_DIR = tempfile.mkdtemp(prefix="finqa_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test.db')}"
os.environ["CHROMA_PERSIST_DIR"] = os.path.join(_TEST_DIR, "chroma")
os.environ["UPLOAD_DIR"] = os.path.join(_TEST_DIR, "uploads")
os.environ.setdefault("OPENAI_API_KEY", "sk-test-not-used")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from langchain_community.embeddings import DeterministicFakeEmbedding  # noqa: E402
from langchain_core.language_models.fake_chat_models import FakeListChatModel  # noqa: E402

from app.main import app  # noqa: E402
from app.rag import ingest, retriever  # noqa: E402

FAKE_ANSWER = "Revenue grew 12% year-over-year according to the excerpt provided."


@pytest.fixture(autouse=True)
def fake_ai_backends(monkeypatch):
    """Replace real OpenAI-backed embeddings/LLM with deterministic fakes."""
    monkeypatch.setattr(ingest, "get_embeddings", lambda: DeterministicFakeEmbedding(size=256))
    monkeypatch.setattr(retriever, "get_llm", lambda: FakeListChatModel(responses=[FAKE_ANSWER]))


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth_headers(client):
    """Register a fresh user and return ready-to-use auth headers."""
    import uuid

    email = f"user-{uuid.uuid4().hex[:10]}@example.com"
    resp = client.post("/auth/register", json={"email": email})
    assert resp.status_code == 201, resp.text
    api_key = resp.json()["api_key"]
    return {"X-API-Key": api_key}


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Generate a small in-memory PDF with real, extractable text."""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    text = (
        "Acme Corp Q2 2026 Earnings Report.\n"
        "Total revenue for the quarter was $42.5 million, up 12% year-over-year.\n"
        "Net income was $6.1 million, compared to $4.9 million in the prior year quarter.\n"
        "Operating expenses increased to $18.3 million driven by R&D investment.\n"
        "The board approved a quarterly dividend of $0.15 per share."
    )
    pdf.multi_cell(0, 10, text)
    return bytes(pdf.output())
