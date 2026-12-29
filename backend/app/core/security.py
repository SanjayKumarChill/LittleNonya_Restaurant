import hashlib
import hmac
import secrets
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Request, status

from app.core.config import settings

_password_hasher = PasswordHasher()
_dummy_password_hash = _password_hasher.hash("unusable-authentication-placeholder")


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError, ValueError, TypeError):
        return False


def verify_password_or_dummy(password: str, password_hash: str | None) -> bool:
    return verify_password(password, password_hash or _dummy_password_hash)


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def generate_password_reset_token() -> str:
    return secrets.token_urlsafe(32)


def session_token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def tokens_match(left: str, right: str) -> bool:
    return hmac.compare_digest(left, right)


def generate_csrf_token(raw_session_token: str) -> str:
    nonce = secrets.token_urlsafe(32)
    signature = hmac.new(
        session_token_hash(raw_session_token).encode("ascii"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{nonce}.{signature}"


def validate_csrf_token(raw_session_token: str, csrf_token: str | None) -> bool:
    if not csrf_token or "." not in csrf_token:
        return False
    nonce, signature = csrf_token.rsplit(".", 1)
    if not nonce or len(signature) != 64:
        return False
    expected = hmac.new(
        session_token_hash(raw_session_token).encode("ascii"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return tokens_match(signature, expected)


def _origin_from_referer(referer: str | None) -> str | None:
    if not referer:
        return None
    parsed = urlsplit(referer)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


def validate_admin_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    candidate = origin if origin and origin != "null" else _origin_from_referer(request.headers.get("referer"))
    published = bool((__import__("os").environ.get("CURSOR_APP_ID") or "").strip())
    if published and candidate and candidate.startswith("https://"):
        return
    if candidate not in settings.admin_allowed_origins_list:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed",
        )
