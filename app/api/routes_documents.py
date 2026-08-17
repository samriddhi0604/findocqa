"""Upload / list / delete document endpoints."""
import os

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.db.models import Document, User
from app.db.session import get_db
from app.rag import ingest
from app.schemas import DocumentDeleteResponse, DocumentListResponse, DocumentResponse

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    if file.content_type != "application/pdf" and not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF files are supported.")

    content = file.file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB}MB limit.",
        )
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    # Create the row first so we have a stable id to key the Chroma collection
    # and stored filename on.
    document = Document(
        user_id=current_user.id,
        filename=file.filename,
        chroma_collection="",
        num_chunks=0,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    file_path = None
    try:
        file_path = ingest.save_upload(file.filename, document.id, content)
        num_chunks = ingest.ingest_pdf(file_path, document.id)
    except Exception as exc:
        db.delete(document)
        db.commit()
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to process PDF: {exc}",
        ) from exc

    document.chroma_collection = ingest.collection_name_for(document.id)
    document.num_chunks = num_chunks
    db.commit()
    db.refresh(document)

    return DocumentResponse.model_validate(document)


@router.get("", response_model=DocumentListResponse)
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentListResponse:
    documents = db.query(Document).filter(Document.user_id == current_user.id).order_by(Document.id).all()
    return DocumentListResponse(documents=[DocumentResponse.model_validate(d) for d in documents])


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentDeleteResponse:
    document = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    ingest.delete_document_vectors(document.id)

    file_path = os.path.join(settings.UPLOAD_DIR, f"{document.id}_{os.path.basename(document.filename)}")
    if os.path.exists(file_path):
        os.remove(file_path)

    db.delete(document)
    db.commit()

    return DocumentDeleteResponse(id=document_id, deleted=True)
