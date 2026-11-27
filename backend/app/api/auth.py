from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..security import create_token, current_user, verify_password
from ..services.common import audit, get_setting

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str
    password: str


def user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.username == body.username.strip().lower()))
    if not u or not u.active or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Wrong username or password")
    audit(db, u, "LOGIN", "user", u.id, f"{u.username} signed in", u.username)
    db.commit()
    return {"token": create_token(u), "user": user_out(u)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.get("/demo-users")
def demo_users(db: Session = Depends(get_db)):
    """Only in demo mode: the published test logins, so evaluators can sign in with one click."""
    from ..seed import DEMO_USERS
    if get_setting(db, "demo_mode", "false") != "true":
        return []
    return [{"username": u, "password": p, "full_name": n, "role": r} for u, p, n, r in DEMO_USERS]
