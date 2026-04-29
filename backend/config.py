"""
Configuration module. All settings from environment variables.
"""

import os
import secrets
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent

# Environment
ENV = os.getenv("ENV", "development")  # "development" | "production"
IS_PROD = ENV == "production"

# HuggingFace
HF_TOKEN = os.getenv("HF_TOKEN", "")
HF_MODEL_ID = os.getenv("HF_MODEL_ID", "Qwen/Qwen2.5-72B-Instruct")
HF_FALLBACK_MODEL = os.getenv("HF_FALLBACK_MODEL", "mistralai/Mistral-7B-Instruct-v0.3")

# Embeddings
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# Storage paths
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "db" / "app.db"
POLICIES_DIR = DATA_DIR / "policies"
CHUNKS_DIR = DATA_DIR / "chunks"
CHROMA_DIR = DATA_DIR / "chroma_db"
PROMPTS_DIR = BASE_DIR / "prompts"

# JWT
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRY_MINUTES = 15
REFRESH_TOKEN_EXPIRY_DAYS = 7

# Cookies
COOKIE_SECURE = IS_PROD  # Only send over HTTPS in production
COOKIE_SAMESITE = "lax"
COOKIE_DOMAIN = os.getenv("COOKIE_DOMAIN", None)  # None = current host

# CORS
CORS_ORIGINS = [
    o.strip() for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",") if o.strip()
]

# RAG
RETRIEVAL_TOP_K = 5
RELEVANCE_THRESHOLD = 0.3
MAX_CHUNK_SIZE = 2000
MIN_CHUNK_SIZE = 100
MAX_UPLOAD_SIZE_MB = 20

# Security
ACCOUNT_LOCKOUT_THRESHOLD = 5  # Failed attempts before lockout
ACCOUNT_LOCKOUT_MINUTES = 15
PASSWORD_MIN_LENGTH = 8
PDF_MAGIC_BYTES = b"%PDF-"

# Rate limits
RATE_LIMIT_AUTH = "5/minute"  # Signup/login
RATE_LIMIT_QUERY = "60/minute"  # Policy Q&A
RATE_LIMIT_UPLOAD = "10/minute"  # Policy upload
RATE_LIMIT_DEFAULT = "100/minute"

# Ensure directories exist
for d in [DATA_DIR, DB_PATH.parent, POLICIES_DIR, CHUNKS_DIR, CHROMA_DIR]:
    d.mkdir(parents=True, exist_ok=True)


def validate_config():
    """Validate critical config at startup. Fails fast on misconfiguration."""
    errors = []

    # JWT secret: must be set and non-trivial
    default_secrets = {"", "dev-secret-change-in-production",
                       "insure-ai-mvp-dev-secret-2024", "change-me"}
    if IS_PROD and JWT_SECRET in default_secrets:
        errors.append("JWT_SECRET must be set to a strong random value in production")
    if not JWT_SECRET:
        # Auto-generate one for dev, but warn
        generated = secrets.token_urlsafe(32)
        print(f"[WARN] JWT_SECRET not set, using ephemeral: {generated[:8]}...", file=sys.stderr)
        os.environ["JWT_SECRET"] = generated

    # HF_TOKEN: warn if missing (LLM calls will fail but app still runs)
    if not HF_TOKEN:
        print("[WARN] HF_TOKEN not set. Policy Q&A will fail until a token is provided.",
              file=sys.stderr)

    # CORS
    if not CORS_ORIGINS:
        errors.append("CORS_ORIGINS must contain at least one origin")

    if errors:
        for e in errors:
            print(f"[FATAL] {e}", file=sys.stderr)
        sys.exit(1)


# Re-read JWT_SECRET after potential generation
def get_jwt_secret() -> str:
    return os.environ.get("JWT_SECRET") or JWT_SECRET
