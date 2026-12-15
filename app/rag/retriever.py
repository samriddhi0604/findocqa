"""Retrieval + LLM answer generation for the /query endpoint."""
from langchain_chroma import Chroma
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.core.config import settings
from app.rag import ingest
from app.rag.demo import ExtractiveChat

SYSTEM_PROMPT = (
    "You are a precise financial analyst assistant. Answer the user's question "
    "using ONLY the provided document excerpts. If the excerpts do not contain "
    "the answer, say you don't have enough information in the document. Be "
    "concise and cite figures exactly as they appear in the source text."
)


def get_llm():
    """Factory for the chat model. Kept as a function so tests can monkeypatch
    it without making real OpenAI calls."""
    if settings.DEMO_MODE:
        return ExtractiveChat()
    return ChatOpenAI(
        model=settings.LLM_MODEL,
        temperature=settings.LLM_TEMPERATURE,
        api_key=settings.OPENAI_API_KEY,
    )


def _build_prompt(question: str, chunks: list) -> str:
    context = "\n\n".join(
        f"[Excerpt {i + 1} | page {c.metadata.get('page', '?')}]\n{c.page_content}"
        for i, c in enumerate(chunks)
    )
    return (
        f"Document excerpts:\n{context}\n\n"
        f"Question: {question}\n\n"
        "Answer using only the excerpts above."
    )


def answer_question(document_id: int, question: str) -> tuple[str, list[dict]]:
    """Retrieve relevant chunks for a document and generate a grounded answer.

    Returns (answer_text, sources) where sources is a list of dicts with
    chunk_index, page, and a text snippet for citation.
    """
    vector_store = Chroma(
        collection_name=ingest.collection_name_for(document_id),
        embedding_function=ingest.get_embeddings(),
        persist_directory=settings.CHROMA_PERSIST_DIR,
    )

    chunks = vector_store.similarity_search(question, k=settings.RETRIEVAL_K)
    if not chunks:
        return (
            "I couldn't find any relevant content in this document to answer that question.",
            [],
        )

    prompt = _build_prompt(question, chunks)
    llm = get_llm()
    response = llm.invoke(
        [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)]
    )
    answer = response.content if hasattr(response, "content") else str(response)

    sources = [
        {
            "chunk_index": c.metadata.get("chunk_index", i),
            "page": c.metadata.get("page"),
            "text": c.page_content[:300],
        }
        for i, c in enumerate(chunks)
    ]

    return answer, sources
