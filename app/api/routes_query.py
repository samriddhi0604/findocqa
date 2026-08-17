"""Q&A query endpoint."""
import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.models import Document, QueryLog, User
from app.db.session import get_db
from app.rag import retriever
from app.schemas import QueryRequest, QueryResponse, SourceChunk

router = APIRouter(tags=["query"])


@router.post("/query", response_model=QueryResponse)
def query_document(
    payload: QueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueryResponse:
    document = (
        db.query(Document)
        .filter(Document.id == payload.document_id, Document.user_id == current_user.id)
        .first()
    )
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    start = time.perf_counter()
    answer, sources = retriever.answer_question(document.id, payload.question)
    latency_ms = (time.perf_counter() - start) * 1000

    log = QueryLog(
        user_id=current_user.id,
        document_id=document.id,
        question=payload.question,
        answer=answer,
        latency_ms=latency_ms,
    )
    db.add(log)
    db.commit()

    return QueryResponse(
        document_id=document.id,
        question=payload.question,
        answer=answer,
        sources=[SourceChunk(**s) for s in sources],
        latency_ms=latency_ms,
    )
