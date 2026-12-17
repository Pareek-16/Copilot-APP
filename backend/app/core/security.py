"""Security helpers: JWT auth, password hashing, input sanitization, and rate limiting."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)

FORBIDDEN_CREDENTIAL_KEYWORDS = (
    "upi pin",
    "mpin",
    "atm pin",
    "cvv",
    "card pin",
    "otp",
    "netbanking password",
)


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a user password using PBKDF2-HMAC-SHA256 with a per-user salt."""
    actual_salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt.encode("utf-8"), 200_000)
    return f"{actual_salt}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt=salt)
    return hmac.compare_digest(candidate, f"{salt}${expected_hex}")


def create_access_token(user_id: str, email: str, settings: Settings, expires_seconds: int = 86400 * 7) -> str:
    """Issue a signed JWT for local authentication mode."""
    now = int(time.time())
    payload = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": now + expires_seconds,
        "iss": "upi-spend-copilot",
    }
    return jwt.encode(payload, settings.local_jwt_secret, algorithm="HS256")


def decode_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate either a Supabase JWT or a local JWT."""
    if settings.supabase_enabled and settings.supabase_jwt_secret.strip():
        try:
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
            )
        except jwt.PyJWTError:
            pass

    if settings.supabase_enabled:
        # Fallback to Supabase Auth user lookup when JWT secret is omitted
        try:
            from supabase import create_client

            client = create_client(settings.supabase_url, settings.supabase_anon_key or settings.supabase_service_role_key)
            resp = client.auth.get_user(token)
            if resp and resp.user:
                return {"sub": str(resp.user.id), "email": resp.user.email or ""}
        except Exception:
            pass

    try:
        return jwt.decode(token, settings.local_jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token expired") from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token") from exc


def sanitize_csv_cell(value: Any) -> str:
    """Prevent CSV formula injection and strip control characters."""
    text = str(value if value is not None else "").strip()
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        # Allow pure negative numbers like -450.00
        if text[0] == "-" and text[1:].replace(".", "", 1).isdigit():
            return text
        text = "'" + text
    return text


def assert_no_sensitive_financial_credentials(text: str) -> None:
    """Ensure the platform never accepts or stores UPI PINs, OTPs, or banking passwords."""
    lower = text.lower()
    for kw in FORBIDDEN_CREDENTIAL_KEYWORDS:
        if kw in lower:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="For your financial safety, UPI Spend Copilot never collects UPI PINs, OTPs, CVVs, or banking passwords.",
            )


class SlidingWindowRateLimiter:
    """Simple per-client sliding-window rate limiter."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> None:
        now = time.time()
        bucket = self._hits[key]
        while bucket and bucket[0] < now - window_seconds:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait a moment before retrying.",
            )
        bucket.append(now)


rate_limiter = SlidingWindowRateLimiter()


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """FastAPI dependency returning the authenticated user's id and email."""
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(client_ip, settings.rate_limit_per_minute)

    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    claims = decode_token(credentials.credentials, settings)
    user_id = str(claims.get("sub") or "")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user claims")
    return {"user_id": user_id, "email": str(claims.get("email") or "")}
