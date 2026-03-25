"""
Tests d'intégration pour les endpoints /api/audits/*.

Couvre : progress, report, pdf, get, list.
"""

import uuid
from unittest.mock import patch, MagicMock

import pytest


class TestGetAuditProgress:
    def test_progress_success(self, client, auth_headers, audit):
        resp = client.get(
            f"/api/audits/{audit.id}/progress", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(audit.id)
        assert data["status"] == "PENDING"
        assert data["progress"] == 0

    def test_progress_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.get(
            f"/api/audits/{fake_id}/progress", headers=auth_headers
        )
        assert resp.status_code == 404

    def test_progress_no_auth(self, client, audit):
        resp = client.get(f"/api/audits/{audit.id}/progress")
        assert resp.status_code == 401


class TestGetAuditReport:
    def test_report_completed_audit(self, client, auth_headers, completed_audit):
        resp = client.get(
            f"/api/audits/{completed_audit.id}/report", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "COMPLETED"
        assert data["report"] is not None
        assert data["document_id"] == str(completed_audit.document_id)

    def test_report_pending_audit_returns_409(self, client, auth_headers, audit):
        """On ne peut pas récupérer le rapport d'un audit non terminé."""
        resp = client.get(
            f"/api/audits/{audit.id}/report", headers=auth_headers
        )
        assert resp.status_code == 409

    def test_report_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.get(
            f"/api/audits/{fake_id}/report", headers=auth_headers
        )
        assert resp.status_code == 404


class TestGetAuditPdf:
    @patch("app.api.audits.StorageService")
    def test_pdf_success(self, mock_storage_cls, client, auth_headers, completed_audit):
        mock_storage = MagicMock()
        mock_storage.presigned_url.return_value = "https://s3.local/annotated.pdf"
        mock_storage_cls.return_value = mock_storage

        resp = client.get(
            f"/api/audits/{completed_audit.id}/pdf", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["url"] == "https://s3.local/annotated.pdf"

    def test_pdf_no_annotated_key_returns_409(self, client, auth_headers, audit):
        """Un audit sans PDF annoté retourne 409."""
        resp = client.get(
            f"/api/audits/{audit.id}/pdf", headers=auth_headers
        )
        assert resp.status_code == 409

    def test_pdf_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.get(
            f"/api/audits/{fake_id}/pdf", headers=auth_headers
        )
        assert resp.status_code == 404


class TestGetAudit:
    def test_get_audit_success(self, client, auth_headers, audit):
        resp = client.get(
            f"/api/audits/{audit.id}", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(audit.id)
        assert data["status"] == "PENDING"
        assert data["anomaly_count"] == 0

    def test_get_audit_with_anomalies(self, client, auth_headers, completed_audit, anomaly):
        resp = client.get(
            f"/api/audits/{completed_audit.id}", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["anomaly_count"] == 1

    def test_get_audit_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.get(
            f"/api/audits/{fake_id}", headers=auth_headers
        )
        assert resp.status_code == 404


class TestListAudits:
    def test_list_empty(self, client, auth_headers):
        resp = client.get("/api/audits", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["audits"] == []
        assert data["total"] == 0

    def test_list_with_audits(self, client, auth_headers, audit):
        resp = client.get("/api/audits", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["audits"][0]["id"] == str(audit.id)

    def test_list_pagination(self, client, auth_headers):
        resp = client.get(
            "/api/audits?page=2&page_size=10", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["page"] == 2
        assert data["page_size"] == 10
        assert data["audits"] == []

    def test_list_no_auth(self, client):
        resp = client.get("/api/audits")
        assert resp.status_code == 401


class TestAuditTenantIsolation:
    """Vérifie qu'un utilisateur ne peut pas accéder aux audits d'une autre org."""

    def test_cannot_access_other_org_audit(self, client, db, audit):
        from app.models.organization import Organization
        from app.models.user import User
        from app.services.auth_service import hash_password, create_access_token

        other_org = Organization(name="Other Corp")
        db.add(other_org)
        db.flush()
        other_user = User(
            email="eve@other.com",
            password_hash=hash_password("password"),
            full_name="Eve",
            role="admin",
            organization_id=other_org.id,
        )
        db.add(other_user)
        db.commit()
        db.refresh(other_user)

        other_token = create_access_token(other_user.id, other_org.id)
        other_headers = {"Authorization": f"Bearer {other_token}"}

        resp = client.get(
            f"/api/audits/{audit.id}", headers=other_headers
        )
        assert resp.status_code == 404

    def test_list_only_own_org_audits(self, client, db, audit):
        from app.models.organization import Organization
        from app.models.user import User
        from app.services.auth_service import hash_password, create_access_token

        other_org = Organization(name="Other Corp")
        db.add(other_org)
        db.flush()
        other_user = User(
            email="eve2@other.com",
            password_hash=hash_password("password"),
            full_name="Eve",
            role="admin",
            organization_id=other_org.id,
        )
        db.add(other_user)
        db.commit()
        db.refresh(other_user)

        other_token = create_access_token(other_user.id, other_org.id)
        other_headers = {"Authorization": f"Bearer {other_token}"}

        resp = client.get("/api/audits", headers=other_headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 0
