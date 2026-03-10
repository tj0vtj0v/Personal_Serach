from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import OAuth2PasswordRequestForm
from typing import Annotated

from app.auth.config import auth_settings
from app.auth.jwt import create_access_token
from app.auth.password import verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> dict:
    if form_data.username != auth_settings.auth_username:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not auth_settings.auth_password_hash or not verify_password(
        form_data.password, auth_settings.auth_password_hash
    ):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(form_data.username)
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
