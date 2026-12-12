"""Settings read from environment variables (see .env.example)."""

import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://sage_rs:change-me@localhost:5432/sage_rs",
)
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
