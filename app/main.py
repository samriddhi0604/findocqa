"""FastAPI application entrypoint."""
from contextlib import asynccontextmanager

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import routes_auth, routes_documents, routes_query
from app.core.config import settings
from app.db.session import init_db
from app.schemas import HealthResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Upload financial documents (10-Ks, earnings reports, investor decks) and ask "
        "natural-language questions against them using retrieval-augmented generation."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    demo = settings.DEMO_MODE
    return HealthResponse(
        status="ok",
        mode="demo" if demo else "live",
        embedding_model="local hashing (demo)" if demo else settings.EMBEDDING_MODEL,
        llm_model="extractive (demo)" if demo else settings.LLM_MODEL,
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        retrieval_k=settings.RETRIEVAL_K,
    )


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/ui/")


app.include_router(routes_auth.router)
app.include_router(routes_documents.router)
app.include_router(routes_query.router)

# Web UI: plain HTML/CSS/JS, no build step.
app.mount("/ui", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="ui")
