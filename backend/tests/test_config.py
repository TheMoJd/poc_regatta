"""Startup safety checks in app.config.Settings."""

import pytest
from app.config import Settings
from pydantic import ValidationError


def _settings(**env):
    return Settings(_env_file=None, **env)


@pytest.mark.parametrize("secret", ["", "   ", "dev-secret-change-me-in-production"])
def test_production_rejects_missing_or_default_jwt_secret(secret):
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(ENVIRONMENT="production", JWT_SECRET=secret)


def test_production_accepts_custom_jwt_secret():
    s = _settings(ENVIRONMENT="production", JWT_SECRET="a" * 64)
    assert s.JWT_SECRET == "a" * 64


def test_development_allows_default_jwt_secret():
    s = _settings(ENVIRONMENT="development")
    assert s.JWT_SECRET == "dev-secret-change-me-in-production"
