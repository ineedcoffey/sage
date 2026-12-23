"""The enrollment token is pasted into a command line, so it must never look like an option."""

import argparse
import uuid
from types import SimpleNamespace

from sage_core.m03_agent_management import router
from sage_core.security import sha256


def test_token_is_never_read_as_an_option(monkeypatch):
    monkeypatch.setattr(router, "new_token", lambda: "-starts-with-a-dash")  # 1 of 64 random tokens does
    stored = []
    db = SimpleNamespace(add=stored.append, commit=lambda: None)

    token = router.create_enrollment_token(db, SimpleNamespace(user_id=uuid.uuid4()))["token"]

    parser = argparse.ArgumentParser()
    parser.add_argument("--token")
    assert parser.parse_args(["--token", token]).token == token
    assert token.startswith("sgt_")
    assert stored[0].token_hash == sha256(token)  # the agent sends the whole token, with the prefix
