"""
Tests unitaires pour app.services.auth_service.

Couvre : hashing, vérification password, création tokens JWT,
register_user, authenticate_user.
"""

import uuid
from datetime import datetime, timezone

import pytest
from jose import jwt

from app.config import settings
from app.services.auth_service import (
    _truncate_for_bcrypt,
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    register_user,
    authenticate_user,
)
from app.models.user import User
from app.models.organization import Organization


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------


class TestPasswordHashing:
    def test_hash_password_returns_bcrypt_hash(self):
        hashed = hash_password("motdepasse")
        assert hashed.startswith("$2b$") or hashed.startswith("$2a$")
        assert hashed != "motdepasse"

    def test_verify_password_correct(self):
        hashed = hash_password("correct")
        assert verify_password("correct", hashed) is True

    def test_verify_password_incorrect(self):
        hashed = hash_password("correct")
        assert verify_password("wrong", hashed) is False

    def test_truncate_for_bcrypt_long_password(self):
        """Bcrypt a une limite de 72 bytes. Les mots de passe longs sont tronqués."""
        long_pw = "a" * 200
        truncated = _truncate_for_bcrypt(long_pw)
        assert len(truncated.encode("utf-8")) <= 72

    def test_truncate_for_bcrypt_short_password(self):
        """Les mots de passe courts ne sont pas modifiés."""
        short_pw = "hello"
        assert _truncate_for_bcrypt(short_pw) == "hello"

    def test_hash_and_verify_long_password(self):
        """Un mot de passe long peut être hashé et vérifié."""
        long_pw = "x" * 200
        hashed = hash_password(long_pw)
        assert verify_password(long_pw, hashed) is True


# ---------------------------------------------------------------------------
# JWT tokens
# ---------------------------------------------------------------------------


class TestJWTTokens:
    def test_create_access_token_structure(self):
        user_id = uuid.uuid4()
        org_id = uuid.uuid4()
        token = create_access_token(user_id, org_id)

        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        assert payload["sub"] == str(user_id)
        assert payload["org_id"] == str(org_id)
        assert payload["type"] == "access"
        assert "exp" in payload

    def test_create_refresh_token_structure(self):
        user_id = uuid.uuid4()
        org_id = uuid.uuid4()
        token = create_refresh_token(user_id, org_id)

        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "refresh"
        assert "exp" in payload

    def test_access_token_expires_before_refresh_token(self):
        uid = uuid.uuid4()
        oid = uuid.uuid4()
        access = jwt.decode(
            create_access_token(uid, oid),
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        refresh = jwt.decode(
            create_refresh_token(uid, oid),
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        assert access["exp"] < refresh["exp"]


# ---------------------------------------------------------------------------
# register_user
# ---------------------------------------------------------------------------


class TestRegisterUser:
    def test_register_creates_org_and_user(self, db):
        user = register_user(
            db,
            email="new@test.com",
            password="password123",
            full_name="New User",
            organization_name="New Org",
        )
        assert user.email == "new@test.com"
        assert user.role == "admin"
        assert user.organization.name == "New Org"
        assert user.is_active is True

    def test_register_duplicate_email_raises(self, db):
        register_user(db, "dup@test.com", "pw1", "First", "Org1")
        with pytest.raises(ValueError, match="existe déjà"):
            register_user(db, "dup@test.com", "pw2", "Second", "Org2")

    def test_register_password_is_hashed(self, db):
        user = register_user(db, "hash@test.com", "cleartext", "User", "Org")
        assert user.password_hash != "cleartext"
        assert verify_password("cleartext", user.password_hash)


# ---------------------------------------------------------------------------
# authenticate_user
# ---------------------------------------------------------------------------


class TestAuthenticateUser:
    def test_authenticate_valid_credentials(self, db, user):
        from tests.conftest import TEST_PASSWORD, TEST_EMAIL

        result = authenticate_user(db, TEST_EMAIL, TEST_PASSWORD)
        assert result is not None
        assert result.id == user.id

    def test_authenticate_wrong_password(self, db, user):
        from tests.conftest import TEST_EMAIL

        result = authenticate_user(db, TEST_EMAIL, "wrongpassword")
        assert result is None

    def test_authenticate_unknown_email(self, db):
        result = authenticate_user(db, "nobody@test.com", "password")
        assert result is None

    def test_authenticate_inactive_user(self, db, user):
        from tests.conftest import TEST_EMAIL, TEST_PASSWORD

        user.is_active = False
        db.commit()
        result = authenticate_user(db, TEST_EMAIL, TEST_PASSWORD)
        assert result is None
