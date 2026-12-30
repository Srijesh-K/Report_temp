from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    log_activity,
    verify_password,
)
from app.config import DEFAULT_AI_PROVIDER, DEFAULT_GEMINI_MODEL, DEFAULT_OPENAI_MODEL
from app.database import get_db
from app.models import User, UserSettings
from app.schemas import AuthResponse, UserLogin, UserOut, UserRegister

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        organization=payload.organization.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    settings = UserSettings(
        user_id=user.id,
        ai_provider=DEFAULT_AI_PROVIDER,
        gemini_model=DEFAULT_GEMINI_MODEL,
        openai_model=DEFAULT_OPENAI_MODEL,
    )
    db.add(settings)
    db.commit()
    db.refresh(user)

    log_activity(db, user.id, "user_registered", "auth", user.id, "Account created", f"Registered as {email}")
    token = create_access_token(user.id)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user.id)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)
