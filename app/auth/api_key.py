import hashlib
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from app.auth.models import ApiKey
from app.database import get_db

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def generate_api_key() -> str:
    return "ska_" + secrets.token_urlsafe(32)


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def lookup_api_key(raw_key: str | None, db: Session) -> ApiKey | None:
    """Resolve a raw key to its record. The team comes only from here."""
    if not raw_key:
        return None

    return db.query(ApiKey).filter(
        ApiKey.key_hash == hash_api_key(raw_key),
        ApiKey.is_active == 1
    ).first()


def get_api_key_principal(
    raw_key: str | None = Depends(api_key_header),
    db: Session = Depends(get_db)
) -> ApiKey:
    api_key = lookup_api_key(raw_key, db)

    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key"
        )

    return api_key
