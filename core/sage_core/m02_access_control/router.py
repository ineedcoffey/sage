"""M2 Access Control: first administrator, login, logout (SDD 4.2)."""

import uuid
from datetime import timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from sage_core.config import COOKIE_SECURE, SESSION_IDLE_MINUTES
from sage_core.db import get_db
from sage_core.models import User, UserSession, now
from sage_core.security import new_token, sha256

router = APIRouter(prefix="/api/v1", tags=["access control"])
COOKIE = "sage_session"
hasher = PasswordHasher()  # Argon2id (SEC-02)
DUMMY_HASH = hasher.hash("no such user")


class SetupIn(BaseModel):
    username: str = Field(min_length=1, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128)  # FR-ADM-03


class LoginIn(BaseModel):
    username: str
    password: str = Field(max_length=128)


class UserOut(BaseModel):
    user_id: uuid.UUID
    username: str
    display_name: str
    role: str


Db = Annotated[Session, Depends(get_db)]


def current_user(db: Db, sage_session: Annotated[str | None, Cookie()] = None) -> User:
    """Dependency: the logged-in user, or HTTP 401."""
    session = db.get(UserSession, sha256(sage_session)) if sage_session else None
    if session is None or session.ended_at is not None or session.user.status != "ACTIVE":
        raise HTTPException(401, "Please log in.")
    if session.last_seen_at < now() - timedelta(minutes=SESSION_IDLE_MINUTES):
        raise HTTPException(401, "Your session has expired. Please log in again.")
    session.last_seen_at = now()
    db.commit()
    return session.user


CurrentUser = Annotated[User, Depends(current_user)]


def admin_user(user: CurrentUser) -> User:
    if user.role != "ADMIN":
        raise HTTPException(403, "Only an Administrator can do this.")
    return user


AdminUser = Annotated[User, Depends(admin_user)]


def _start_session(db: Session, response: Response, user: User) -> None:
    token = new_token()
    user.last_login_at = now()
    db.add(UserSession(token_hash=sha256(token), user_id=user.user_id))
    db.commit()
    # HttpOnly: JavaScript cannot read the cookie. SameSite=strict: other sites cannot use it.
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=COOKIE_SECURE, path="/api")


def _user_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(User)) or 0


@router.get("/setup")
def setup_status(db: Db) -> dict[str, bool]:
    return {"admin_exists": _user_count(db) > 0}


@router.post("/setup/admin", response_model=UserOut, status_code=201)
def create_first_admin(data: SetupIn, response: Response, db: Db) -> User:
    """Works only while no account exists (FR-ADM-01)."""
    db.execute(text("SELECT pg_advisory_xact_lock(1)"))  # two requests at once: only one can win
    if _user_count(db) > 0:
        raise HTTPException(409, "An Administrator account already exists.")
    user = User(
        username=data.username,
        display_name=data.display_name,
        role="ADMIN",
        password_hash=hasher.hash(data.password),
    )
    db.add(user)
    db.flush()
    _start_session(db, response, user)
    return user


@router.post("/auth/login", response_model=UserOut)
def login(data: LoginIn, response: Response, db: Db) -> User:
    user = db.scalar(select(User).where(User.username == data.username))
    try:
        # Unknown users are checked against a dummy hash: same message, same time (FR-ADM-04).
        hasher.verify(user.password_hash if user else DUMMY_HASH, data.password)
        valid = user is not None and user.status == "ACTIVE"
    except Argon2Error:
        valid = False
    if not valid:
        raise HTTPException(401, "Invalid user name or password")
    _start_session(db, response, user)
    return user


@router.post("/auth/logout", status_code=204)
def logout(response: Response, db: Db, sage_session: Annotated[str | None, Cookie()] = None) -> None:
    session = db.get(UserSession, sha256(sage_session)) if sage_session else None
    if session:
        session.ended_at = now()
        db.commit()
    response.delete_cookie(COOKIE, path="/api")


@router.get("/auth/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
