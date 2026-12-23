"""Settings read from environment variables (see .env.example)."""

import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://sage_rs:change-me@localhost:5432/sage_rs",
)
REPORTING_API_KEY = os.getenv("REPORTING_API_KEY", "")

# Language model (SW-05). Without LLM_BASE_URL and LLM_API_KEY every report is a template report.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")  # e.g. https://<resource>.openai.azure.com/openai/v1
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_TIMEOUT_SECONDS = 120
