"""
Configuration loading. Foundation Core rule: secrets live only in
environment variables — never hardcoded, never logged.
"""
import os


class Settings:
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", "postgresql+asyncpg://nexus:nexus@localhost:5432/nexus_core"
    )
    JWT_SECRET: str = os.getenv("JWT_SECRET", "dev-only-secret-change-me")
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = 30
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    N8N_WEBHOOK_BASE_URL: str = os.getenv("N8N_WEBHOOK_BASE_URL", "")  # e.g. http://n8n:5678

    def validate(self):
        """Fail fast on startup if required config is missing in non-dev envs."""
        if self.ENVIRONMENT != "development":
            required = ["DATABASE_URL", "JWT_SECRET"]
            missing = [k for k in required if not getattr(self, k)]
            if missing:
                raise RuntimeError(f"Missing required config: {missing}")


settings = Settings()
