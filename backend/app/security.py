from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User

ALGORITHM = "HS256"
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    raw = password.encode()
    return len(raw) <= 72 and bcrypt.checkpw(raw, hashed.encode())


# Checked when the email is unknown, so response time does not reveal accounts.
DUMMY_HASH = hash_password("not-a-real-password")


def create_token(user: User) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_minutes)
    return jwt.encode(
        {"sub": str(user.id), "ver": user.token_version, "exp": expires},
        settings.jwt_secret,
        algorithm=ALGORITHM,
    )


def user_from_token(token: str, db: Session) -> User | None:
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        user = db.get(User, int(payload["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        return None
    if not user or not user.is_active or payload.get("ver") != user.token_version:
        return None
    return user


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    user = user_from_token(creds.credentials, db) if creds else None
    if not user:
        raise HTTPException(401, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    return user


def current_admin(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Admin access required")
    return user
