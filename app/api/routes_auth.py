"""API key issuance."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import generate_api_key, hash_api_key
from app.db.models import User
from app.db.session import get_db
from app.schemas import RegisterRequest, RegisterResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")

    api_key = generate_api_key()
    user = User(email=payload.email, api_key_hash=hash_api_key(api_key))
    db.add(user)
    db.commit()
    db.refresh(user)

    return RegisterResponse(email=user.email, api_key=api_key)
