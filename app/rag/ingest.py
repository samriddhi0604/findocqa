"""PDF loading, chunking, embedding, and Chroma upsert."""
import os

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.rag.demo import HashingEmbeddings


def get_embeddings():
    """Factory for the embeddings model. Kept as a function (not a module-level
    singleton) so tests can monkeypatch it without touching the OpenAI network."""
    if settings.DEMO_MODE:
        return HashingEmbeddings()
    return OpenAIEmbeddings(model=settings.EMBEDDING_MODEL, api_key=settings.OPENAI_API_KEY)


def collection_name_for(document_id: int) -> str:
    return f"doc_{document_id}"


def load_and_split_pdf(file_path: str) -> list:
    """Load a PDF and split it into overlapping text chunks."""
    loader = PyPDFLoader(file_path)
    pages = loader.load()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(pages)

    if not chunks:
        raise ValueError("No extractable text found in the uploaded PDF.")

    for i, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = i

    return chunks


def ingest_pdf(file_path: str, document_id: int) -> int:
    """Chunk a PDF, embed the chunks, and upsert them into a per-document
    Chroma collection. Returns the number of chunks stored."""
    chunks = load_and_split_pdf(file_path)

    vector_store = Chroma(
        collection_name=collection_name_for(document_id),
        embedding_function=get_embeddings(),
        persist_directory=settings.CHROMA_PERSIST_DIR,
    )
    ids = [f"{document_id}-{i}" for i in range(len(chunks))]
    vector_store.add_documents(documents=chunks, ids=ids)

    return len(chunks)


def delete_document_vectors(document_id: int) -> None:
    """Remove a document's collection from the Chroma persistent store."""
    vector_store = Chroma(
        collection_name=collection_name_for(document_id),
        embedding_function=get_embeddings(),
        persist_directory=settings.CHROMA_PERSIST_DIR,
    )
    vector_store.delete_collection()


def save_upload(filename: str, document_id: int, content: bytes) -> str:
    """Persist an uploaded file's raw bytes to disk and return the path."""
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    safe_name = f"{document_id}_{os.path.basename(filename)}"
    path = os.path.join(settings.UPLOAD_DIR, safe_name)
    with open(path, "wb") as f:
        f.write(content)
    return path
