from typing import Annotated

import jwt
from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.auth.jwt import decode_access_token
from app.db.base import get_session
from app.db.models import User


def get_current_user(
    access_token: Annotated[str | None, Cookie()] = None,
    session: Annotated[Session, Depends(get_session)] = None,
) -> User:
    if access_token is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = decode_access_token(access_token)
        username = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Token invalid or expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token invalid or expired")
    user = session.execute(
        select(User).where(User.username == username)
    ).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def require_admin(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user
