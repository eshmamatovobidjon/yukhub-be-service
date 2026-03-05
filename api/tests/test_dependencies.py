"""Tests for the dependencies module."""
import pytest
from fastapi import HTTPException

from app.dependencies import get_current_user
from app.services.auth_service import create_token
from app.config import settings


class FakeRequest:
    """Minimal request-like object with cookies dict."""

    def __init__(self, cookies: dict | None = None):
        self.cookies = cookies or {}


class TestGetCurrentUser:
    def test_missing_cookie_returns_401(self):
        req = FakeRequest()
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(req)
        assert exc_info.value.status_code == 401

    def test_invalid_token_returns_401(self):
        req = FakeRequest(cookies={"yukhub_token": "garbage.token.here"})
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(req)
        assert exc_info.value.status_code == 401

    def test_valid_token_returns_user(self):
        token = create_token(5, "bob", 2, "BobCorp")
        req = FakeRequest(cookies={"yukhub_token": token})
        user = get_current_user(req)
        assert user.id == 5
        assert user.username == "bob"
        assert user.tenant_id == 2
        assert user.tenant_name == "BobCorp"
