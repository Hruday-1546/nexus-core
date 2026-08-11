"""
One-time seed script: creates a single Admin user so you have something
to log in with. There's no public /register endpoint by design (Foundation
Core's user creation goes through admin-only flows) — this script is the
Phase 1 stand-in for that.

Run with (from the nexus-api container):
    python -m scripts.seed_admin

Reads email/password from env vars, with dev-friendly defaults:
    SEED_ADMIN_EMAIL=admin@casterly.com
    SEED_ADMIN_PASSWORD=admin123
"""
import asyncio
import os
import uuid

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models import User

EMAIL = os.getenv("SEED_ADMIN_EMAIL", "admin@casterly.com")
PASSWORD = os.getenv("SEED_ADMIN_PASSWORD", "admin123")


async def seed_admin():
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == EMAIL))
        existing = result.scalar_one_or_none()

        if existing:
            print(f"User '{EMAIL}' already exists — skipping.")
            return

        admin = User(
            id=uuid.uuid4(),
            email=EMAIL,
            password_hash=hash_password(PASSWORD),
            role="Admin",
            is_active=True,
        )
        db.add(admin)
        await db.commit()
        print(f"Created Admin user: {EMAIL} / {PASSWORD}")
        print("(Change this password before going anywhere near production.)")


if __name__ == "__main__":
    asyncio.run(seed_admin())
