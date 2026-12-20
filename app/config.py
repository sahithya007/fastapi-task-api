"""Application settings, read from environment variables.

Every setting has a local-development default so the API runs out of the
box. In any real deployment, set ``SECRET_KEY`` (and usually
``DATABASE_URL``) through the environment -- see ``.env.example``.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the API."""

    app_name: str = "FastAPI Task API"
    # SQLite file in the project root by default.
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./tasks.db")
    # Development-only default. Override SECRET_KEY in production.
    secret_key: str = os.getenv(
        "SECRET_KEY", "dev-only-change-me-in-production"
    )
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expire_minutes: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
    )
    # bcrypt cost factor. 12 is a sensible production default; the test
    # suite lowers it so hashing does not slow the tests down.
    bcrypt_rounds: int = int(os.getenv("BCRYPT_ROUNDS", "12"))


settings = Settings()
