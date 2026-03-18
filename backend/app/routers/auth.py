from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordRequestForm
from typing import Annotated
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.auth.jwt import create_access_token
from app.auth.config import auth_settings
from app.auth.password import verify_password
from app.auth.dependencies import get_current_user
from app.db.base import get_session
from app.db.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    user = session.execute(
        select(User).where(User.username == form_data.username)
    ).scalar_one_or_none()
    if not user or not user.is_active or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(user.username)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=auth_settings.jwt_ttl_minutes * 60,
    )
    return {"ok": True}


@router.post("/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie(key="access_token", samesite="lax", httponly=True)
    return {"ok": True}


@router.get("/me")
def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    return {"username": current_user.username, "is_admin": current_user.is_admin}
