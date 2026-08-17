# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

**AI-Powered Financial Document Q&A API** — a REST API that lets authenticated users
upload financial documents (10-Ks, earnings reports, investor decks) and ask natural-language
questions against them, using retrieval-augmented generation (RAG).

This is a portfolio project built to demonstrate backend engineering + applied AI skills for
software engineering job applications. Prioritize a working, demoable, well-structured system
over exhaustive feature coverage — the goal is a few focused hours of build time producing
something real and explainable in an interview, not a sprawling half-finished app.

## Tech Stack

- **Language:** Python 3.11+
- **API framework:** FastAPI
- **Vector store:** Chroma (local/embedded — no external service needed)
- **Relational DB:** PostgreSQL (query/user/document logging), SQLite acceptable for local dev
- **RAG orchestration:** LangChain
- **Auth:** API-key based auth to start (JWT is a stretch goal, not required for v1)
- **Package/env management:** venv + pip, or uv if available

## Project Structure

```
app/
  main.py              # FastAPI app entrypoint
  api/
    routes_documents.py   # upload/list/delete document endpoints
    routes_query.py        # Q&A query endpoint
    routes_auth.py          # API key issuance/validation
  core/
    config.py            # settings (env vars, DB URL, model config)
    security.py           # API key auth dependency
  db/
    models.py             # SQLAlchemy models: User, Document, QueryLog
    session.py             # DB session/engine setup
  rag/
    ingest.py             # PDF loading, chunking, embedding, Chroma upsert
    retriever.py           # retrieval + LLM answer generation
  tests/
    test_documents.py
    test_query.py
requirements.txt
.env.example
README.md
```

## Core Endpoints (v1 scope)

- `POST /documents/upload` — accepts a PDF, chunks it, embeds it, stores it in Chroma;
  logs the upload in Postgres (filename, user, timestamp).
- `GET /documents` — list documents uploaded by the authenticated user.
- `POST /query` — accepts `{document_id, question}`, retrieves relevant chunks, calls the LLM,
  returns an answer with cited source chunks. Logs the query (user, document, latency) to Postgres.
- `DELETE /documents/{id}` — remove a document and its vectors.

All endpoints (except health check) require a valid API key passed via header.

## Commands

```bash
# setup
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in DATABASE_URL and LLM API key

# run locally
uvicorn app.main:app --reload

# run tests
pytest

# db migrations (if using alembic)
alembic upgrade head
```

## Conventions

- Keep endpoint handlers thin — business logic (chunking, retrieval, DB writes) lives in
  `rag/` and `db/`, not inline in route functions.
- Every response should be a Pydantic model — no raw dicts returned from endpoints.
- Log query latency on every `/query` call (`QueryLog.latency_ms`) — this is needed later
  to report a real, measured performance number instead of a placeholder.
- Do not hardcode API keys, DB URLs, or secrets — always read from `.env` via `core/config.py`.
- Prefer small, working increments: get upload -> embed -> query working end-to-end on one
  PDF before adding auth, logging, or multi-document support.

## Honesty note for resume use

Any performance claim about this project (response latency, retrieval accuracy, number of
users/documents supported) must come from something actually run and measured in this repo —
e.g. a value read from `QueryLog.latency_ms` after real test queries — not an estimated or
invented number. If a metric hasn't been measured yet, leave it out rather than guessing.