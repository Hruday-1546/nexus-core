"""
Security utilities for Foundation Core (Section 3.1: Authentication &
Token Management). This is the ONLY place password hashing and JWT
encode/decode logic should live — every auth-related endpoint imports
from here rather than reimplementing it.
"""
import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import bcrypt
from jose import jwt, JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models import User, RevokedToken

# Plain Bearer scheme — not OAuth2PasswordBearer, because our /login endpoint
# takes a JSON body ({"email", "password"}), not the OAuth2 form-encoded
# username/password format that OAuth2PasswordBearer's flow expects Swagger
# to submit. This way "Authorize" in Swagger just takes a pasted token.
bearer_scheme = HTTPBearer()


# --- Password hashing ---
# Using bcrypt directly rather than passlib: passlib 1.7.4's bcrypt backend
# breaks against bcrypt >=4.1 (removed the `__about__` attribute it probes
# for), so going straight to the bcrypt library avoids that whole problem.

def hash_password(plain_password: str) -> str:
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


# --- JWT creation ---

def _create_token(data: dict, expires_delta: timedelta) -> str:
    to_encode = data.copy()
    now = datetime.utcnow()
    to_encode.update({
        "iat": now,
        "exp": now + expires_delta,
        "jti": str(uuid.uuid4()),  # unique id per token, needed for revocation
    })
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user: User) -> str:
    """Short-lived token used to authenticate API requests."""
    return _create_token(
        {
            "sub": str(user.id),
            "email": user.email,
            "role": user.role,
            # Multi-tenant context (Section 9, CSF #6). Present on every token
            # from now on so tenant-scoped queries have something to read once
            # enforcement is switched on later — not enforced anywhere yet.
            "company_id": str(user.company_id) if user.company_id else None,
            "type": "access",
        },
        timedelta(minutes=settings.JWT_EXPIRY_MINUTES),
    )


def create_refresh_token(user: User) -> str:
    """Longer-lived token used only to obtain a new access token."""
    return _create_token(
        {"sub": str(user.id), "type": "refresh"},
        timedelta(days=7),
    )


# --- JWT validation ---

def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def is_token_revoked(db: AsyncSession, jti: str) -> bool:
    result = await db.execute(select(RevokedToken).where(RevokedToken.jti == jti))
    return result.scalar_one_or_none() is not None


# --- Dependency for protecting routes ---

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Use as a route dependency to require a valid, non-revoked access token:

        @router.get("/protected")
        async def protected_route(current_user: User = Depends(get_current_user)):
            ...
    """
    token = credentials.credentials
    payload = decode_token(token)

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Not an access token")

    if await is_token_revoked(db, payload["jti"]):
        raise HTTPException(status_code=401, detail="Token has been revoked")

    result = await db.execute(select(User).where(User.id == payload["sub"]))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    return user


def require_role(*allowed_roles: str):
    """
    RBAC dependency factory (Section 3.2). Usage:

        @router.delete("/companies/{id}", dependencies=[Depends(require_role("Admin"))])
    """
    async def checker(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if current_user.role not in allowed_roles:
            from app.core.audit import write_audit_log  # local import avoids a circular import at module load time
            await write_audit_log(
                db, user_id=current_user.id, resource_type="Auth", action="access_denied",
                new_value={"required_roles": list(allowed_roles), "actual_role": current_user.role},
            )
            await db.commit()
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user
    return checker
