"""Tests for the web UI wiring and the offline demo-mode backends."""
from langchain_core.messages import HumanMessage, SystemMessage

from app.rag.demo import ExtractiveChat, HashingEmbeddings


def test_health_reports_settings(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["mode"] == "live"
    assert body["chunk_size"] == 1000 and body["retrieval_k"] == 4


def test_ui_is_served(client):
    assert client.get("/", follow_redirects=False).status_code in (302, 307)
    page = client.get("/ui/")
    assert page.status_code == 200 and "FinDocQA" in page.text
    assert client.get("/ui/app.js").status_code == 200
    assert client.get("/ui/sample/meridian-freight-fy2026-sample.pdf").status_code == 200


def test_hashing_embeddings_are_stable_and_related_texts_are_closer():
    emb = HashingEmbeddings()
    assert emb.embed_query("total revenue") == emb.embed_query("total revenue")

    def dot(a, b):
        return sum(x * y for x, y in zip(a, b))

    q = emb.embed_query("what was the dividend per share")
    near = emb.embed_documents(["The board declared a dividend of $0.40 per share."])[0]
    far = emb.embed_documents(["Fuel prices are our largest variable cost."])[0]
    assert dot(q, near) > dot(q, far)


def test_extractive_chat_returns_best_sentence_and_handles_no_match():
    prompt = (
        "Document excerpts:\n[Excerpt 1 | page 0]\n"
        "Total revenue was $812.4 million. Fuel is our largest cost.\n\n"
        "Question: What was total revenue?\n\nAnswer using only the excerpts above."
    )
    reply = ExtractiveChat().invoke([SystemMessage(content="x"), HumanMessage(content=prompt)])
    assert "812.4" in reply.content

    nothing = prompt.replace("What was total revenue?", "zebra giraffe")
    reply = ExtractiveChat().invoke([SystemMessage(content="x"), HumanMessage(content=nothing)])
    assert "do not seem to contain" in reply.content


def test_demo_mode_end_to_end(client, auth_headers, monkeypatch):
    """With DEMO_MODE on and no fakes, upload + query work fully offline."""
    from app.core.config import settings
    from app.rag import ingest, retriever

    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(ingest, "get_embeddings", lambda: HashingEmbeddings())
    monkeypatch.setattr(retriever, "get_llm", lambda: ExtractiveChat())

    assert client.get("/health").json()["mode"] == "demo"
    sample = client.get("/ui/sample/meridian-freight-fy2026-sample.pdf").content
    up = client.post("/documents/upload", headers=auth_headers, files={"file": ("s.pdf", sample, "application/pdf")})
    assert up.status_code == 201
    resp = client.post("/query", headers=auth_headers, json={"document_id": up.json()["id"], "question": "What was total revenue?"})
    assert resp.status_code == 200
    assert "812.4" in resp.json()["answer"]


def test_extractive_chat_handles_sentences_wrapped_across_lines():
    prompt = (
        "Document excerpts:\n[Excerpt 1 | page 0]\n"
        "Total debt was $402.0 million, and the net debt\nto EBITDA ratio was 1.9 times.\n\n"
        "Question: How much debt?\n\nAnswer using only the excerpts above."
    )
    reply = ExtractiveChat().invoke([SystemMessage(content="x"), HumanMessage(content=prompt)])
    assert "1.9 times" in reply.content


def test_static_demo_assets_match_the_sample_pdf(client):
    chunks = client.get("/ui/sample/chunks.json").json()
    assert len(chunks) >= 3
    assert any("812.4" in c["text"] for c in chunks)
    assert client.get("/ui/static-engine.js").status_code == 200
