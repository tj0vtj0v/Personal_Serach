from typing import Annotated

import jwt
from fastapi import Cookie, HTTPException

from app.auth.config import auth_settings
from app.auth.jwt import decode_access_token


def get_current_user(access_token: Annotated[str | None, Cookie()] = None) -> str:
    if access_token is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = decode_access_token(access_token)
        sub = payload.get("sub")
        if sub is None:
            raise HTTPException(status_code=401, detail="Token invalid or expired")
        return sub
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token invalid or expired")
