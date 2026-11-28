from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import re
import secrets
from typing import Literal
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
import jwt
from jwt import InvalidTokenError

from app.core.config import Settings

AccountContext = Literal["student", "admin"]

JWT_ISSUER = "decanddash-api"
AUDIENCE_BY_CONTEXT: dict[AccountContext, str] = {
    "student": "decanddash-student",
    "admin": "decanddash-admin",
}

COMMON_WEAK_PASSWORDS = frozenset(
    {
        "password",
        "password1",
        "password123",
        "12345678",
        "123456789",
        "qwerty12",
        "qwerty123",
        "admin123",
        "welcome1",
        "letmein1",
    }
)

_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


def validate_password_strength(plain_password: str) -> str:
    """Enforce strong password rules without exposing inputs in errors."""
    if not isinstance(plain_password, str):
        raise ValueError("Password must be a string.")
    if len(plain_password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(plain_password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    if plain_password.strip() != plain_password:
        raise ValueError("Password must not start or end with spaces.")
    if not re.search(r"[A-Za-z]", plain_password) or not re.search(r"\d", plain_password):
        raise ValueError("Password must include at least one letter and one number.")
    if plain_password.lower() in COMMON_WEAK_PASSWORDS:
        raise ValueError("Password is too common. Please choose a stronger password.")
    return plain_password


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not plain_password or len(plain_password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def _derive_access_signing_key(context: AccountContext, settings: Settings) -> bytes:
    """Cryptographically separate Student vs Admin JWT signing keys from JWT_SECRET_KEY."""
    return hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"),
        f"decanddash:access:{context}:v1".encode("utf-8"),
        hashlib.sha256,
    ).digest()


def create_access_token(
    *,
    subject_id: str,
    account_type: AccountContext,
    role: str,
    settings: Settings,
    family_id: str | None = None,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a short-lived context-bound JWT access token and return (token, expires_in_sec)."""
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    exp = now + delta

    payload = {
        "sub": subject_id,
        "acct": account_type,
        "role": role,
        "iss": JWT_ISSUER,
        "aud": AUDIENCE_BY_CONTEXT[account_type],
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    if family_id:
        payload["fam"] = family_id

    signing_key = _derive_access_signing_key(account_type, settings)
    token = jwt.encode(payload, signing_key, algorithm=settings.JWT_ALGORITHM)
    expires_in = max(1, int(delta.total_seconds()))
    return token, expires_in


def decode_access_token(
    token: str,
    *,
    expected_account_type: AccountContext,
    settings: Settings,
) -> dict:
    """Decode and validate JWT signature, expiry, issuer, audience, and account context."""
    signing_key = _derive_access_signing_key(expected_account_type, settings)
    expected_aud = AUDIENCE_BY_CONTEXT[expected_account_type]

    payload = jwt.decode(
        token,
        signing_key,
        algorithms=[settings.JWT_ALGORITHM],
        audience=expected_aud,
        issuer=JWT_ISSUER,
        options={
            "require": ["sub", "acct", "role", "iss", "aud", "iat", "exp", "jti"],
            "verify_signature": True,
            "verify_exp": True,
            "verify_aud": True,
            "verify_iss": True,
        },
    )
    if payload.get("acct") != expected_account_type:
        raise InvalidTokenError("Token account context mismatch.")
    return payload


def generate_refresh_token() -> str:
    """Generate a high-entropy opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(
    raw_token: str,
    *,
    account_type: AccountContext,
    settings: Settings,
) -> str:
    """Derive a non-reversible HMAC-SHA256 digest bound to the account context."""
    return hmac.new(
        settings.JWT_REFRESH_SECRET_KEY.encode("utf-8"),
        f"decanddash:refresh:{account_type}:v1:{raw_token}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
