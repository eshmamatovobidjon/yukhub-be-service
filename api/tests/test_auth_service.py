"""Tests for auth_service.py — JWT creation, decoding, password hashing."""
import pytest
from jose import jwt, JWTError

from app.config import settings
from app.services.auth_service import (
    create_token,
    decode_token,
    hash_password,
    verify_password,
)

settings.JWT_SECRET = "test-secret-key-at-least-32-characters"


class TestPasswordHashing:
    def test_hash_and_verify(self):
        hashed = hash_password("mysecret")
        assert hashed != "mysecret"
        assert verify_password("mysecret", hashed)

    def test_wrong_password_fails(self):
        hashed = hash_password("correct")
        assert not verify_password("wrong", hashed)

    def test_hash_is_bcrypt(self):
        hashed = hash_password("test")
        assert hashed.startswith("$2b$")


class TestJWT:
    def test_create_and_decode_token(self):
        token = create_token(1, "alice", 10, "Acme Corp")
        payload = decode_token(token)
        assert payload["sub"] == "alice"
        assert payload["user_id"] == 1
        assert payload["tenant_id"] == 10
        assert payload["tenant_name"] == "Acme Corp"
        assert "exp" in payload

    def test_tampered_token_fails(self):
        token = create_token(1, "alice", 10, "Acme Corp")
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(JWTError):
            decode_token(tampered)

    def test_wrong_secret_fails(self):
        token = create_token(1, "alice", 10, "Acme Corp")
        with pytest.raises(JWTError):
            jwt.decode(token, "wrong-secret", algorithms=["HS256"])
