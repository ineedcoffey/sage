"""Settings read from environment variables (see .env.example)."""

import os
from pathlib import Path


def _flag(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://sage:change-me@localhost:5432/sage",
)
CATALOG_DIR = Path(os.getenv("CATALOG_DIR", str(Path(__file__).resolve().parents[2] / "catalog")))

# Sessions (FR-ADM-06). COOKIE_SECURE must be on as soon as HTTPS is used (SEC-01).
SESSION_IDLE_MINUTES = 30
COOKIE_SECURE = _flag("COOKIE_SECURE", "false")

# core-worker
WORKER_INTERVAL_SECONDS = float(os.getenv("WORKER_INTERVAL_SECONDS", "1"))
COOL_DOWN_SECONDS = int(os.getenv("COOL_DOWN_SECONDS", "30"))  # FR-ANL-17
AGENT_OFFLINE_SECONDS = 90  # FR-ADM-13
MAX_CLOCK_OFFSET_MS = 2000  # FR-ANL-09
CORRELATION_RETRY_SECONDS = int(os.getenv("CORRELATION_RETRY_SECONDS", "60"))  # FR-ANL-27

# Security platform (M7). The password is a read-only account of the Wazuh indexer.
WAZUH_URL = os.getenv("WAZUH_URL", "")
WAZUH_USER = os.getenv("WAZUH_USER", "")
WAZUH_PASSWORD = os.getenv("WAZUH_PASSWORD", "")
WAZUH_CA_FILE = os.getenv("WAZUH_CA_FILE", "")
WAZUH_INDEX_PATTERN = os.getenv("WAZUH_INDEX_PATTERN", "wazuh-alerts-*")
WAZUH_MIN_LEVEL = int(os.getenv("WAZUH_MIN_LEVEL", "3"))

# Reporting Service (M13)
REPORTING_URL = os.getenv("REPORTING_URL", "")
REPORTING_API_KEY = os.getenv("REPORTING_API_KEY", "")
