import base64
import hashlib
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

STORAGE_DIR = BASE_DIR / "storage"
TEMPLATES_DIR = STORAGE_DIR / "templates"
PREVIEWS_DIR = STORAGE_DIR / "previews"
SUPPORTING_DIR = STORAGE_DIR / "supporting"
REPORTS_DIR = STORAGE_DIR / "reports"

for directory in (STORAGE_DIR, TEMPLATES_DIR, PREVIEWS_DIR, SUPPORTING_DIR, REPORTS_DIR):
    directory.mkdir(parents=True, exist_ok=True)


def _load_or_create_secret(filename: str) -> str:
    env_val = os.getenv("JWT_SECRET_KEY", "").strip()
    if env_val:
        return env_val
    secret_path = BASE_DIR / filename
    if secret_path.exists():
        return secret_path.read_text(encoding="utf-8").strip()
    generated = secrets.token_urlsafe(48)
    secret_path.write_text(generated, encoding="utf-8")
    return generated


SECRET_KEY = _load_or_create_secret(".jwt_secret")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days

# Derive a valid 32-byte url-safe base64 Fernet key from SECRET_KEY
_digest = hashlib.sha256(SECRET_KEY.encode("utf-8")).digest()
FERNET_KEY = base64.urlsafe_b64encode(_digest)

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'reportforge.db').as_posix()}")

DEFAULT_AI_PROVIDER = os.getenv("DEFAULT_AI_PROVIDER", "gemini")
DEFAULT_GEMINI_MODEL = os.getenv("DEFAULT_GEMINI_MODEL", "gemini-3.5-flash")
DEFAULT_OPENAI_MODEL = os.getenv("DEFAULT_OPENAI_MODEL", "gpt-4o-mini")
ENV_GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
ENV_OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,https://report-temp.vercel.app",
    ).split(",")
    if origin.strip()
]
