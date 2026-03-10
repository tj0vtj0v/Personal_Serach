from pwdlib import PasswordHash

_ph = PasswordHash.recommended()


def get_password_hash(password: str) -> str:
    return _ph.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _ph.verify(plain, hashed)
    except Exception:
        return False
