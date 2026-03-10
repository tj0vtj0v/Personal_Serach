from datetime import datetime, timezone


def test_create_access_token_returns_decodable_jwt():
    from app.auth.jwt import create_access_token, decode_access_token

    token = create_access_token("admin")
    payload = decode_access_token(token)
    assert payload["sub"] == "admin"
    assert payload["exp"] > datetime.now(timezone.utc).timestamp()


def test_create_access_token_exp_within_ttl():
    from datetime import timedelta

    from app.auth.config import auth_settings
    from app.auth.jwt import create_access_token, decode_access_token

    before = datetime.now(timezone.utc)
    token = create_access_token("admin")
    payload = decode_access_token(token)
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    expected_exp = before + timedelta(minutes=auth_settings.jwt_ttl_minutes)
    assert abs((exp - expected_exp).total_seconds()) < 5
