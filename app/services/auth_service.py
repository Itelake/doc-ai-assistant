import hashlib
import secrets
import bcrypt
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.config import settings
from app.database import get_db

oauth2_scheme = HTTPBearer()

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "type": "access",
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

async def create_refresh_token(db: AsyncSession, user_id: str) -> str:
    from app.models import RefreshToken
    
    jti = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    
    payload = {
        "sub": user_id,
        "type": "refresh",
        "jti": jti,
        "exp": expires_at,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    
    db.add(RefreshToken(
        jti=jti,
        user_id=int(user_id),
        token_hash=_hash_token(token),
        expires_at=expires_at,
    ))
    await db.commit()
    return token

async def rotate_refresh_token(db: AsyncSession, old_token: str) -> tuple[str, str]:
    from app.models import RefreshToken
    
    unauthorized = HTTPException(status_code=401, detail="Invalid refresh token")
    
    try:
        payload = jwt.decode(old_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.PyJWTError:
        raise unauthorized
    
    if payload.get("type") != "refresh":
        raise unauthorized
    
    jti = payload.get("jti")
    user_id = payload.get("sub")
    
    record = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
    
    if record is None or record.token_hash != _hash_token(old_token):
        raise unauthorized
    
    if record.revoked:
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == record.user_id)
            .values(revoked=True)
        )
        await db.commit()
        raise unauthorized
    
    # отзываем старый
    record.revoked = True
    await db.commit()
    
    # создаём новые
    new_access = create_access_token(user_id)
    new_refresh = await create_refresh_token(db, user_id)
    return new_access, new_refresh

async def revoke_refresh_token(db: AsyncSession, token: str) -> None:
    from app.models import RefreshToken
    
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"verify_exp": False}
        )
    except jwt.PyJWTError:
        return
    
    jti = payload.get("jti")
    if not jti:
        return
    
    await db.execute(
        update(RefreshToken).where(RefreshToken.jti == jti).values(revoked=True)
    )
    await db.commit()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
):
    from app.models import User
    
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get("type") != "access":
            raise credentials_exception
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception
    
    user = await db.scalar(select(User).where(User.id == int(user_id)))
    if user is None or not user.is_active:
        raise credentials_exception
    return user