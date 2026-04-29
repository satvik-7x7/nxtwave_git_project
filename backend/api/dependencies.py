"""
Auth middleware - JWT token verification via httpOnly cookies.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, Request, Response, status

import config
from models import database as db

ACCESS_COOKIE = "ia_access"
REFRESH_COOKIE = "ia_refresh"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _create_token(payload: dict, expires_delta: timedelta) -> tuple[str, datetime]:
    exp = datetime.now(timezone.utc) + expires_delta
    payload = {**payload, "exp": exp, "iat": datetime.now(timezone.utc), "jti": uuid.uuid4().hex}
    token = jwt.encode(payload, config.get_jwt_secret(), algorithm=config.JWT_ALGORITHM)
    return token, exp


def create_access_token(user_id: int, username: str, role: str) -> tuple[str, datetime]:
    return _create_token(
        {"sub": str(user_id), "username": username, "role": role, "type": "access"},
        timedelta(minutes=config.ACCESS_TOKEN_EXPIRY_MINUTES),
    )


def create_refresh_token(user_id: int, username: str, role: str) -> tuple[str, datetime, str]:
    exp = datetime.now(timezone.utc) + timedelta(days=config.REFRESH_TOKEN_EXPIRY_DAYS)
    jti = uuid.uuid4().hex
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "type": "refresh",
        "exp": exp,
        "iat": datetime.now(timezone.utc),
        "jti": jti,
    }
    token = jwt.encode(payload, config.get_jwt_secret(), algorithm=config.JWT_ALGORITHM)
    return token, exp, jti


def decode_token(token: str, expected_type: str = "access") -> dict:
    try:
        payload = jwt.decode(token, config.get_jwt_secret(), algorithms=[config.JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    if payload.get("type") != expected_type:
        raise HTTPException(status_code=401, detail=f"Expected {expected_type} token")

    # Check revocation for refresh tokens
    if expected_type == "refresh" and db.is_token_revoked(payload.get("jti", "")):
        raise HTTPException(status_code=401, detail="Token revoked")

    return payload


def set_auth_cookies(response: Response, access: str, refresh: str):
    # Access token - short-lived
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access,
        httponly=True,
        secure=config.COOKIE_SECURE,
        samesite=config.COOKIE_SAMESITE,
        max_age=config.ACCESS_TOKEN_EXPIRY_MINUTES * 60,
        path="/",
    )
    # Refresh token - scoped to /api/auth only
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh,
        httponly=True,
        secure=config.COOKIE_SECURE,
        samesite=config.COOKIE_SAMESITE,
        max_age=config.REFRESH_TOKEN_EXPIRY_DAYS * 24 * 3600,
        path="/api/auth",
    )


def clear_auth_cookies(response: Response):
    response.delete_cookie(key=ACCESS_COOKIE, path="/")
    response.delete_cookie(key=REFRESH_COOKIE, path="/api/auth")


async def get_current_user(request: Request) -> dict:
    """Read access token from cookie, verify, load user."""
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    payload = decode_token(token, expected_type="access")
    user = db.get_user_by_id(int(payload["sub"]))
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


async def require_adjuster(user: dict = Depends(get_current_user)) -> dict:
    if user["role"] != "adjuster":
        raise HTTPException(status_code=403, detail="Adjuster access required")
    return user


def get_client_info(request: Request) -> tuple[str, str]:
    """Extract IP and user-agent for audit logging."""
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or \
         request.headers.get("x-real-ip", "") or \
         (request.client.host if request.client else "unknown")
    ua = request.headers.get("user-agent", "")[:500]
    return ip, ua
