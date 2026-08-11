"""
Authentication & Token Management (Foundation Core, Section 3.1)
JWT generation, validation, refresh, revocation.
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    is_token_revoked,
    get_current_user,
)
from app.core.config import settings
from app.core.audit import write_audit_log
from app.models import User, RevokedToken

router = APIRouter()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LogoutRequest(BaseModel):
    access_token: str


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Email + password -> JWT access token + refresh token."""
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        # Same error for "no such user" and "wrong password" — don't leak which one.
        # user_id is None here since we either don't have a matching account,
        # or (deliberately) don't want to confirm the account's identity in the log
        # for a failed attempt against it.
        await write_audit_log(
            db, user_id=None, resource_type="Auth", action="login_failure",
            new_value={"attempted_email": payload.email},
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.is_active:
        await write_audit_log(
            db, user_id=user.id, resource_type="Auth", action="login_failure",
            new_value={"reason": "account_inactive"},
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is inactive")

    await write_audit_log(db, user_id=user.id, resource_type="Auth", action="login_success")
    await db.commit()

    return TokenResponse(
        access_token=create_access_token(user),
        refresh_token=create_refresh_token(user),
    )


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Refresh token -> new access token."""
    decoded = decode_token(payload.refresh_token)

    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Not a refresh token")

    if await is_token_revoked(db, decoded["jti"]):
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    result = await db.execute(select(User).where(User.id == decoded["sub"]))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    return AccessTokenResponse(access_token=create_access_token(user))


@router.post("/logout")
async def logout(payload: LogoutRequest, db: AsyncSession = Depends(get_db)):
    """Revoke an access token immediately, before its natural expiry."""
    decoded = decode_token(payload.access_token)

    revoked = RevokedToken(
        jti=decoded["jti"],
        expires_at=datetime.utcfromtimestamp(decoded["exp"]),
    )
    db.add(revoked)
    await db.commit()

    return {"message": "Logged out"}


@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    """Returns the currently authenticated user — useful to test a token works."""
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
        "company_id": str(current_user.company_id) if current_user.company_id else None,
        "is_active": current_user.is_active,
    }
