def test_verify_password_correct():
    from app.auth.password import get_password_hash, verify_password

    hashed = get_password_hash("secret")
    assert verify_password("secret", hashed) is True


def test_verify_password_wrong():
    from app.auth.password import get_password_hash, verify_password

    hashed = get_password_hash("secret")
    assert verify_password("wrong", hashed) is False
