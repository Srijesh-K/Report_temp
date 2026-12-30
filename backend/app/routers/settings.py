from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import decrypt_secret, encrypt_secret, get_current_user, log_activity, mask_secret
from app.config import (
    DEFAULT_AI_PROVIDER,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OPENAI_MODEL,
    ENV_GEMINI_API_KEY,
    ENV_OPENAI_API_KEY,
)
from app.database import get_db
from app.models import User, UserSettings
from app.schemas import SettingsOut, SettingsUpdate
from app.services.ai_service import normalize_gemini_model, test_ai_connection

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _get_or_create_settings(db: Session, user_id: str) -> UserSettings:
    settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    if not settings:
        settings = UserSettings(
            user_id=user_id,
            ai_provider=DEFAULT_AI_PROVIDER,
            gemini_model=DEFAULT_GEMINI_MODEL,
            openai_model=DEFAULT_OPENAI_MODEL,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def _to_settings_out(settings: UserSettings) -> SettingsOut:
    user_gem = decrypt_secret(settings.encrypted_gemini_key)
    user_oai = decrypt_secret(settings.encrypted_openai_key)
    eff_gem = user_gem or ENV_GEMINI_API_KEY
    eff_oai = user_oai or ENV_OPENAI_API_KEY
    return SettingsOut(
        ai_provider=settings.ai_provider,
        gemini_model=normalize_gemini_model(settings.gemini_model),
        openai_model=settings.openai_model,
        has_gemini_key=bool(eff_gem),
        has_openai_key=bool(eff_oai),
        gemini_key_masked=mask_secret(user_gem) if user_gem else ("Configured via server .env" if ENV_GEMINI_API_KEY else ""),
        openai_key_masked=mask_secret(user_oai) if user_oai else ("Configured via server .env" if ENV_OPENAI_API_KEY else ""),
        using_env_gemini_fallback=bool(not user_gem and ENV_GEMINI_API_KEY),
        using_env_openai_fallback=bool(not user_oai and ENV_OPENAI_API_KEY),
    )


@router.get("", response_model=SettingsOut)
def get_settings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = _get_or_create_settings(db, current_user.id)
    return _to_settings_out(settings)


@router.put("", response_model=SettingsOut)
def update_settings(
    payload: SettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = _get_or_create_settings(db, current_user.id)

    if payload.ai_provider in ("gemini", "openai"):
        settings.ai_provider = payload.ai_provider
    if payload.gemini_model is not None and payload.gemini_model.strip():
        settings.gemini_model = normalize_gemini_model(payload.gemini_model)
    if payload.openai_model is not None and payload.openai_model.strip():
        settings.openai_model = payload.openai_model.strip()

    if payload.clear_gemini_key:
        settings.encrypted_gemini_key = ""
    elif payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        settings.encrypted_gemini_key = encrypt_secret(payload.gemini_api_key.strip())

    if payload.clear_openai_key:
        settings.encrypted_openai_key = ""
    elif payload.openai_api_key is not None and payload.openai_api_key.strip():
        settings.encrypted_openai_key = encrypt_secret(payload.openai_api_key.strip())

    db.commit()
    db.refresh(settings)
    log_activity(
        db,
        current_user.id,
        "settings_updated",
        "settings",
        settings.id,
        "AI settings updated",
        f"Provider: {settings.ai_provider}",
    )
    return _to_settings_out(settings)


@router.post("/test")
def test_connection(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = _get_or_create_settings(db, current_user.id)
    provider = settings.ai_provider
    if provider == "openai":
        key = decrypt_secret(settings.encrypted_openai_key) or ENV_OPENAI_API_KEY
        model = settings.openai_model
    else:
        key = decrypt_secret(settings.encrypted_gemini_key) or ENV_GEMINI_API_KEY
        model = normalize_gemini_model(settings.gemini_model)

    if not key:
        raise HTTPException(status_code=400, detail=f"No API key configured for {provider}")

    try:
        msg = test_ai_connection(provider, model, key)
        return {"ok": True, "provider": provider, "model": model, "message": msg}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Connection test failed: {exc}")
