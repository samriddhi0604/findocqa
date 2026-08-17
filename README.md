# 📊 FinDocQA — AI-Powered Financial Document Q&A API

A REST API that lets authenticated users upload financial documents (10-Ks,
earnings reports, investor decks) and ask natural-language questions against
them, using retrieval-augmented generation (RAG).

Built as a focused backend + applied-AI portfolio project: a small surface
area, done properly — typed end-to-end, tested without hitting a real LLM,
and structured the way a production service would be.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688)
![LangChain](https://img.shields.io/badge/LangChain-1.3-1C3C3C)
![Chroma](https://img.shields.io/badge/vector%20store-Chroma-6E56CF)
![Tests](https://img.shields.io/badge/tests-14%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## What it does

1. **Register** → get an API key.
2. **Upload a PDF** → it's chunked, embedded, and stored in a per-document
   Chroma collection. The upload is logged in a relational DB.
3. **Ask a question about that document** → the API retrieves the most
   relevant chunks, sends them to an LLM as grounding context, and returns an
   answer with the source excerpts it was built from. Every query is logged
   with its latency.

```
┌──────────┐   PDF    ┌─────────────┐   chunks    ┌──────────────┐
│  Client  │ ───────▶ │  /documents │ ───────────▶ │  Embeddings   │
│          │          │   /upload   │              │  (OpenAI)     │
└──────────┘          └─────────────┘              └──────┬───────┘
     │                                                     │ vectors
     │  question                                           ▼
     │                                             ┌──────────────┐
     │                                             │    Chroma     │
     │                                             │ (per-document │
     │                                             │  collection)  │
     │                                             └──────┬───────┘
     ▼                                                     │ top-k chunks
┌──────────┐          ┌─────────────┐   context    ┌──────▼───────┐
│  Client  │ ◀─────── │   /query    │ ◀─────────── │  Chat LLM     │
│ (answer+ │          │  (logged to │              │  (OpenAI)     │
│ sources) │          │  Postgres)  │              └──────────────┘
└──────────┘          └─────────────┘
```

## Tech stack

| Layer            | Choice                                             |
|-------------------|-----------------------------------------------------|
| API framework      | FastAPI + Pydantic v2 (typed request/response models everywhere) |
| RAG orchestration  | LangChain (PDF loading, chunking, retrieval, prompting) |
| Vector store       | Chroma — embedded, no external service to stand up |
| Relational DB      | SQLAlchemy 2.0, SQLite by default / PostgreSQL in production |
| Auth               | Hashed API keys via a custom header dependency |
| Tests              | pytest + FastAPI `TestClient`, LLM/embeddings swapped for deterministic fakes |

## Why these design decisions

- **Per-document Chroma collections.** Each document gets its own
  `doc_{id}` collection, so deleting a document is a single
  `delete_collection()` call instead of a filtered delete across a shared
  index.
- **API keys are hashed, never stored in plaintext.** `POST /auth/register`
  returns the key exactly once; only its SHA-256 hash is persisted, mirroring
  how you'd handle secrets in a real system.
- **Embeddings/LLM are behind factory functions** (`get_embeddings()`,
  `get_llm()`) instead of module-level singletons. Tests monkeypatch these
  factories to deterministic fakes, so the entire suite runs offline with
  **no `OPENAI_API_KEY` required and no network calls** — a real key is only
  needed to actually run the app.
- **Every response is a Pydantic model** — no raw dicts leave a route
  handler, so the OpenAPI schema at `/docs` is always accurate.
- **Query latency is logged on every call** (`QueryLog.latency_ms`), so
  performance can be reported from real measured data instead of a guess.

## Project structure

```
app/
  main.py                   # FastAPI app, lifespan startup, router wiring
  schemas.py                 # Pydantic request/response models
  api/
    routes_auth.py            # POST /auth/register
    routes_documents.py        # upload / list / delete documents
    routes_query.py             # POST /query
  core/
    config.py                 # env-driven settings (pydantic-settings)
    security.py                # API-key auth dependency
  db/
    models.py                 # User, Document, QueryLog (SQLAlchemy 2.0)
    session.py                  # engine/session setup
  rag/
    ingest.py                 # PDF load -> chunk -> embed -> Chroma upsert
    retriever.py                # similarity search -> prompt -> LLM answer
  tests/
    conftest.py                # fixtures: isolated temp DB/vectors, fake AI backends
    test_documents.py           # auth + upload/list/delete coverage
    test_query.py                # query + logging coverage
requirements.txt
.env.example
```

## API reference

All endpoints except `/health` require an `X-API-Key` header.

| Method | Path                    | Description                                        |
|--------|--------------------------|-----------------------------------------------------|
| GET    | `/health`                 | Liveness check                                       |
| POST   | `/auth/register`           | Register with an email, receive an API key (shown once) |
| POST   | `/documents/upload`         | Upload a PDF (multipart `file`); chunks + embeds it     |
| GET    | `/documents`                 | List documents you've uploaded                        |
| DELETE | `/documents/{id}`             | Delete a document and its vectors                       |
| POST   | `/query`                       | `{document_id, question}` → grounded answer + sources + latency |

Full interactive docs (Swagger UI) are served at `/docs` once the app is
running.

### Example session

```bash
# 1. Register and grab an API key
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com"}'
# -> {"email": "you@example.com", "api_key": "..."}

# 2. Upload a 10-K
curl -X POST http://localhost:8000/documents/upload \
  -H "X-API-Key: <your-api-key>" \
  -F "file=@acme_10k.pdf"
# -> {"id": 1, "filename": "acme_10k.pdf", "num_chunks": 42, "created_at": "..."}

# 3. Ask a question
curl -X POST http://localhost:8000/query \
  -H "X-API-Key: <your-api-key>" \
  -H "Content-Type: application/json" \
  -d '{"document_id": 1, "question": "What was total revenue last quarter?"}'
# -> {"answer": "...", "sources": [...], "latency_ms": 842.3}
```

## Getting started

```bash
# 1. Set up the environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
# then edit .env and set OPENAI_API_KEY (required to actually embed/answer)

# 3. Run
uvicorn app.main:app --reload
# -> http://127.0.0.1:8000/docs
```

Tables are created automatically on startup (SQLite by default — no
migration step needed for local dev). To use Postgres instead, set
`DATABASE_URL=postgresql://user:password@host:5432/dbname` in `.env`.

## Testing

```bash
pytest app/tests/ -v
```

14 tests cover registration, per-user document scoping, upload validation,
delete cleanup, query logging, and auth failure modes — all running fully
offline. The embeddings model and chat LLM are swapped for deterministic
fakes (`DeterministicFakeEmbedding`, `FakeListChatModel`) via dependency
injection, so the suite needs no API key and no network access, while the
real `/documents/upload` → `/query` code path is exercised exactly as it
runs in production.

## Honest limitations

- No real latency/accuracy numbers are quoted anywhere in this README —
  none have been measured against a production OpenAI key yet. Once the app
  is run against real documents, those numbers can be pulled straight from
  `QueryLog.latency_ms`.
- Auth is a single static API key per user, not JWT/OAuth — sufficient for
  a portfolio demo, called out here rather than overstated.
- No Alembic migrations yet; schema is created via `Base.metadata.create_all`
  on startup, which is fine for SQLite/local dev but would need a real
  migration tool before a Postgres production deploy.

## License

MIT — see [LICENSE](LICENSE).
