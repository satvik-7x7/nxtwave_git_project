"""
Auth routes - signup, login, logout, refresh, me.
Cookie-based with access + refresh tokens.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from models.schemas import SignupRequest, LoginRequest, UserResponse, AuthResponse
from models import database as db
from api.dependencies import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, decode_token,
    set_auth_cookies, clear_auth_cookies,
    get_current_user, get_client_info,
    ACCESS_COOKIE, REFRESH_COOKIE,
)
from api.rate_limit import limiter
import config

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse)
@limiter.limit(config.RATE_LIMIT_AUTH)
async def signup(request: Request, req: SignupRequest, response: Response):
    ip, ua = get_client_info(request)

    if db.get_user_by_username(req.username):
        db.audit("signup_failed", details={"reason": "username_exists", "username": req.username},
                 ip_address=ip, user_agent=ua, success=False)
        raise HTTPException(status_code=400, detail="Username already exists")

    pw_hash = hash_password(req.password)
    user_id = db.create_user(req.username, req.email, pw_hash, req.role)
    if not user_id:
        raise HTTPException(status_code=500, detail="Failed to create user")

    access_token, _ = create_access_token(user_id, req.username, req.role)
    refresh_token, _, _ = create_refresh_token(user_id, req.username, req.role)
    set_auth_cookies(response, access_token, refresh_token)

    db.reset_login_attempts(user_id)
    db.audit("signup", user_id=user_id, details={"role": req.role},
             ip_address=ip, user_agent=ua)

    user = db.get_user_by_id(user_id)
    return AuthResponse(user=UserResponse(**user), message="Account created")


@router.post("/login", response_model=AuthResponse)
@limiter.limit(config.RATE_LIMIT_AUTH)
async def login(request: Request, req: LoginRequest, response: Response):
    ip, ua = get_client_info(request)
    user = db.get_user_by_username(req.username)

    # Constant-time-ish response on non-existent user
    if not user:
        db.audit("login_failed", details={"reason": "unknown_user", "username": req.username},
                 ip_address=ip, user_agent=ua, success=False)
        raise HTTPException(status_code=401, detail="Invalid username or password")

    # Check lockout
    if db.is_account_locked(user):
        db.audit("login_blocked", user_id=user["id"], details={"reason": "account_locked"},
                 ip_address=ip, user_agent=ua, success=False)
        raise HTTPException(
            status_code=423,
            detail=f"Account locked. Try again in {config.ACCOUNT_LOCKOUT_MINUTES} minutes."
        )

    if not verify_password(req.password, user["password_hash"]):
        count = db.increment_failed_login(user["id"])
        db.audit("login_failed", user_id=user["id"],
                 details={"reason": "bad_password", "attempt": count},
                 ip_address=ip, user_agent=ua, success=False)
        raise HTTPException(status_code=401, detail="Invalid username or password")

    # Success
    db.reset_login_attempts(user["id"])
    access_token, _ = create_access_token(user["id"], user["username"], user["role"])
    refresh_token, _, _ = create_refresh_token(user["id"], user["username"], user["role"])
    set_auth_cookies(response, access_token, refresh_token)

    db.audit("login", user_id=user["id"], ip_address=ip, user_agent=ua)

    fresh_user = db.get_user_by_id(user["id"])
    return AuthResponse(user=UserResponse(**fresh_user), message="Login successful")


@router.post("/refresh")
async def refresh_token(request: Request, response: Response):
    """Rotate access token using refresh token. Also rotates refresh (token rotation)."""
    refresh = request.cookies.get(REFRESH_COOKIE)
    if not refresh:
        raise HTTPException(status_code=401, detail="No refresh token")

    payload = decode_token(refresh, expected_type="refresh")
    user_id = int(payload["sub"])
    user = db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    # Revoke old refresh token (prevents replay)
    from datetime import datetime, timezone
    old_exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    db.revoke_token(payload["jti"], user_id, old_exp)

    # Issue new pair
    access_token, _ = create_access_token(user_id, user["username"], user["role"])
    refresh_token, _, _ = create_refresh_token(user_id, user["username"], user["role"])
    set_auth_cookies(response, access_token, refresh_token)

    ip, ua = get_client_info(request)
    db.audit("token_refresh", user_id=user_id, ip_address=ip, user_agent=ua)

    return {"message": "Tokens refreshed"}


@router.post("/logout")
async def logout(request: Request, response: Response):
    """Revoke refresh token and clear cookies."""
    refresh = request.cookies.get(REFRESH_COOKIE)
    user_id = None

    if refresh:
        try:
            payload = decode_token(refresh, expected_type="refresh")
            user_id = int(payload["sub"])
            from datetime import datetime, timezone
            old_exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
            db.revoke_token(payload["jti"], user_id, old_exp)
        except HTTPException:
            pass

    clear_auth_cookies(response)

    if user_id:
        ip, ua = get_client_info(request)
        db.audit("logout", user_id=user_id, ip_address=ip, user_agent=ua)

    return {"message": "Logged out"}


@router.get("/me", response_model=UserResponse)
async def me(user: dict = Depends(get_current_user)):
    return UserResponse(**user)
