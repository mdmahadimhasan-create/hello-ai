from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi_limiter.depends import RateLimiter
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from app.core.database import get_db
from app.core.config import settings
from app.models.entities import User, RefreshSession
from app.schemas.auth import RegisterIn, LoginIn, GoogleIn, PasswordIn, PasswordVerifyIn, RefreshIn
from app.services.auth import provision_user, issue_tokens, authenticate_password, set_password
from app.security.dependencies import current_user
from app.security.tokens import decode_token
import hashlib

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/register", dependencies=[Depends(RateLimiter(times=5, seconds=60))])
async def register(data: RegisterIn, db: AsyncSession = Depends(get_db)):
    if await db.scalar(select(User.id).where(User.email == data.email.lower())):
        raise HTTPException(409, "Email already registered")
    user = await provision_user(db, data.email, data.name)
    user.password_hash = __import__("app.security.passwords", fromlist=["hash_password"]).hash_password(data.password)
    await db.commit()
    return await issue_tokens(db, user)

@router.post("/login", dependencies=[Depends(RateLimiter(times=5, seconds=60))])
async def login(data: LoginIn, db: AsyncSession = Depends(get_db)):
    user = await authenticate_password(db, data.email, data.password)
    return await issue_tokens(db, user)

@router.post("/google", dependencies=[Depends(RateLimiter(times=10, seconds=60))])
async def google_login(data: GoogleIn, db: AsyncSession = Depends(get_db)):
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(503, "Google authentication is not configured")
    try:
        info = id_token.verify_oauth2_token(data.id_token, google_requests.Request(), settings.GOOGLE_CLIENT_ID)
    except Exception:
        raise HTTPException(401, "Invalid Google identity token")
    if not info.get("email_verified") or not info.get("sub") or not info.get("email"):
        raise HTTPException(401, "Google account email is not verified")
    user = await provision_user(db, info["email"], info.get("name"), info["sub"])
    if not user.is_active or user.is_blocked:
        raise HTTPException(403, "Account unavailable")
    await db.commit()
    return await issue_tokens(db, user)

@router.post("/password/set")
async def password_set(data: PasswordIn, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await set_password(db, user, data.password, data.current_password)
    return {"ok": True}

@router.post("/password/verify", dependencies=[Depends(RateLimiter(times=5, seconds=60))])
async def password_verify(data: PasswordVerifyIn, user: User = Depends(current_user)):
    # Google sign-in already established the account identity; verify the password
    # against that authenticated account, matching the supplied HTML frontend.
    from app.security.passwords import verify_password
    if not user.password_hash or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Incorrect password")
    return {"access_token": __import__("app.security.tokens", fromlist=["create_access_token"]).create_access_token(user.id, user.role.value)}

@router.post("/refresh")
async def refresh(data: RefreshIn, db: AsyncSession = Depends(get_db)):
    payload = decode_token(data.refresh_token)
    if not payload or payload.get("type") != "refresh" or not payload.get("jti"):
        raise HTTPException(401, "Invalid refresh token")
    jti_hash = hashlib.sha256(payload["jti"].encode()).hexdigest()
    session = await db.scalar(select(RefreshSession).where(RefreshSession.jti_hash == jti_hash))
    if not session or session.revoked_at or session.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(401, "Refresh token expired or revoked")
    session.revoked_at = datetime.now(timezone.utc)
    user = await db.get(User, session.user_id)
    if not user or user.is_blocked or not user.is_active:
        raise HTTPException(403, "Account unavailable")
    await db.commit()
    return await issue_tokens(db, user)

@router.post("/logout")
async def logout(data: RefreshIn, db: AsyncSession = Depends(get_db)):
    payload = decode_token(data.refresh_token)
    if payload and payload.get("jti"):
        hashed = hashlib.sha256(payload["jti"].encode()).hexdigest()
        session = await db.scalar(select(RefreshSession).where(RefreshSession.jti_hash == hashed))
        if session and not session.revoked_at:
            session.revoked_at = datetime.now(timezone.utc)
            await db.commit()
    return {"ok": True}
