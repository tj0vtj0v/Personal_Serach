from datetime import datetime, timedelta, timezone

import jwt

from app.auth.config import auth_settings


def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=auth_settings.jwt_ttl_minutes)
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(payload, auth_settings.jwt_secret_key, algorithm="HS256")


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, auth_settings.jwt_secret_key, algorithms=["HS256"])
