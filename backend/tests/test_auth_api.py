"""
Tests d'intégration pour les endpoints /api/auth/*.

Couvre : register, login, refresh, me.
"""

from app.config import settings
from app.services.auth_service import create_refresh_token
from jose import jwt


class TestRegisterEndpoint:
    def test_register_success(self, client):
        resp = client.post(
            "/api/auth/register",
            json={
                "email": "new@example.com",
                "password": "StrongP@ss1",
                "full_name": "Bob Dupont",
                "organization_name": "Startup Inc",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "new@example.com"
        assert data["full_name"] == "Bob Dupont"
        assert data["role"] == "admin"
        assert "organization_id" in data
        assert data["organization_name"] == "Startup Inc"

    def test_register_duplicate_email(self, client, user):
        """Un email déjà utilisé retourne 409."""
        from tests.conftest import TEST_EMAIL

        resp = client.post(
            "/api/auth/register",
            json={
                "email": TEST_EMAIL,
                "password": "AnotherP@ss1",
                "full_name": "Clone",
                "organization_name": "Other Org",
            },
        )
        assert resp.status_code == 409

    def test_register_invalid_email(self, client):
        resp = client.post(
            "/api/auth/register",
            json={
                "email": "not-an-email",
                "password": "P@ss",
                "full_name": "X",
                "organization_name": "Y",
            },
        )
        assert resp.status_code == 422

    def test_register_missing_fields(self, client):
        resp = client.post("/api/auth/register", json={"email": "a@b.com"})
        assert resp.status_code == 422


class TestLoginEndpoint:
    def test_login_success(self, client, user):
        from tests.conftest import TEST_EMAIL, TEST_PASSWORD

        resp = client.post(
            "/api/auth/login",
            data={
                "username": TEST_EMAIL,
                "password": TEST_PASSWORD,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

        # Vérifier que l'access token est valide
        payload = jwt.decode(
            data["access_token"],
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
        )
        assert payload["type"] == "access"
        assert payload["sub"] == str(user.id)

    def test_login_wrong_password(self, client, user):
        from tests.conftest import TEST_EMAIL

        resp = client.post(
            "/api/auth/login",
            data={
                "username": TEST_EMAIL,
                "password": "wrongpassword",
            },
        )
        assert resp.status_code == 401

    def test_login_unknown_email(self, client):
        resp = client.post(
            "/api/auth/login",
            data={
                "username": "nobody@example.com",
                "password": "whatever",
            },
        )
        assert resp.status_code == 401


class TestRefreshEndpoint:
    def test_refresh_success(self, client, user):
        refresh_token = create_refresh_token(user.id, user.organization_id)
        resp = client.post(
            "/api/auth/refresh",
            json={
                "refresh_token": refresh_token,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data

    def test_refresh_with_access_token_fails(self, client, access_token):
        """Un access token ne peut pas être utilisé pour le refresh."""
        resp = client.post(
            "/api/auth/refresh",
            json={
                "refresh_token": access_token,
            },
        )
        assert resp.status_code == 401

    def test_refresh_with_invalid_token(self, client):
        resp = client.post(
            "/api/auth/refresh",
            json={
                "refresh_token": "invalid.token.here",
            },
        )
        assert resp.status_code == 401

    def test_refresh_inactive_user(self, client, user, db):
        """Un utilisateur désactivé ne peut pas rafraîchir son token."""
        refresh_token = create_refresh_token(user.id, user.organization_id)
        user.is_active = False
        db.commit()
        resp = client.post(
            "/api/auth/refresh",
            json={
                "refresh_token": refresh_token,
            },
        )
        assert resp.status_code == 401


class TestMeEndpoint:
    def test_me_success(self, client, auth_headers, user):
        resp = client.get("/api/auth/me", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == user.email
        assert data["full_name"] == user.full_name
        assert data["role"] == "admin"

    def test_me_no_token(self, client):
        resp = client.get("/api/auth/me")
        assert resp.status_code == 401

    def test_me_invalid_token(self, client):
        resp = client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        assert resp.status_code == 401
