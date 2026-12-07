
import pytest
from jose import JWTError

from app.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)


def test_password_hashing():
    password = "SecurePassword123!"

    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("WrongPassword123!", hashed)


def test_jwt_token_creation():
    token = create_access_token({
        "sub": "1"
    })

    assert isinstance(token, str)
    assert len(token) > 0


def test_jwt_token_decoding():
    token = create_access_token({
        "sub": "1"
    })

    payload = decode_access_token(token)

    assert payload["sub"] == "1"
    assert "exp" in payload


def test_invalid_jwt_token():
    with pytest.raises(JWTError):
        decode_access_token("invalid.jwt.token")
