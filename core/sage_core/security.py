"""Small helpers for secrets: random tokens are stored only as SHA-256 hashes."""

import hashlib
import secrets


def new_token() -> str:
    return secrets.token_urlsafe(32)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def same(a: str, b: str) -> bool:
    """Compare in constant time, so that the answer time does not leak the secret."""
    return secrets.compare_digest(a.encode(), b.encode())
