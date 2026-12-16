import hashlib, secrets
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from app.core.config import settings

def create_access_token(user_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "role": role, "type": "access",
                       "iat": now, "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_MINUTES)},
                      settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

def create_refresh_token(user_id: int):
    jti = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": str(user_id), "jti": jti, "type": "refresh",
                        "iat": now, "exp": now + timedelta(days=settings.REFRESH_TOKEN_DAYS)},
                       settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, hashlib.sha256(jti.encode()).hexdigest(), now + timedelta(days=settings.REFRESH_TOKEN_DAYS)

def decode_token(token: str):
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        return None
