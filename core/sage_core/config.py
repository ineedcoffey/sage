"""Settings read from environment variables (see .env.example)."""

import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://sage:change-me@localhost:5432/sage",
)
WORKER_INTERVAL_SECONDS = float(os.getenv("WORKER_INTERVAL_SECONDS", "10"))
