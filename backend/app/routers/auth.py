from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..schemas import LoginIn, PasswordIn, ProfileIn, RegisterIn, TokenOut, UserOut
from ..security import DUMMY_HASH, create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api", tags=["auth"])


def token_for(user: User) -> TokenOut:
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)) -> TokenOut:
    user = User(email=body.email.lower(), name=body.name.strip() or "User",
                password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists") from None
    return token_for(user)


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    valid = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(401, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(403, "This account has been disabled")
    return token_for(user)


@router.get("/me")
def me(user: User = Depends(current_user)) -> UserOut:
    return user


@router.patch("/me")
def update_me(body: ProfileIn, user: User = Depends(current_user),
              db: Session = Depends(get_db)) -> UserOut:
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(user, key, value)
    db.commit()
    return user


@router.post("/me/password")
def change_password(body: PasswordIn, user: User = Depends(current_user),
                    db: Session = Depends(get_db)) -> TokenOut:
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    db.commit()
    return token_for(user)
