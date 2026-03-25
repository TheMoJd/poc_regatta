"""
Tests d'intégration pour les endpoints /api/documents/*.

Couvre : upload, list, get, delete, download, start_audit.
Les appels S3 et Celery sont mockés.
"""

import io
import uuid
from unittest.mock import patch, MagicMock

import pytest

from app.models.document import Document


class TestUploadDocument:
    @patch("app.api.documents.StorageService")
    def test_upload_pdf_success(self, mock_storage_cls, client, auth_headers):
        mock_storage_cls.return_value = MagicMock()
        pdf_content = b"%PDF-1.4 fake content"
        resp = client.post(
            "/api/documents/upload",
            headers=auth_headers,
            files={"file": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["filename"] == "test.pdf"
        assert data["file_size"] == len(pdf_content)
        assert "id" in data

    def test_upload_non_pdf_rejected(self, client, auth_headers):
        resp = client.post(
            "/api/documents/upload",
            headers=auth_headers,
            files={"file": ("test.txt", io.BytesIO(b"hello"), "text/plain")},
        )
        assert resp.status_code == 400
        assert "PDF" in resp.json()["detail"]

    @patch("app.api.documents.StorageService")
    @patch("app.api.documents.settings")
    def test_upload_too_large(self, mock_settings, mock_storage_cls, client, auth_headers):
        mock_settings.MAX_UPLOAD_SIZE_MB = 0  # 0 MB = tout fichier est trop gros
        mock_storage_cls.return_value = MagicMock()
        resp = client.post(
            "/api/documents/upload",
            headers=auth_headers,
            files={"file": ("big.pdf", io.BytesIO(b"%PDF-" + b"x" * 100), "application/pdf")},
        )
        assert resp.status_code == 413

    def test_upload_no_auth(self, client):
        resp = client.post(
            "/api/documents/upload",
            files={"file": ("test.pdf", io.BytesIO(b"%PDF-1"), "application/pdf")},
        )
        assert resp.status_code == 401


class TestListDocuments:
    def test_list_empty(self, client, auth_headers):
        resp = client.get("/api/documents", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["documents"] == []
        assert data["total"] == 0

    def test_list_with_documents(self, client, auth_headers, document):
        resp = client.get("/api/documents", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["documents"][0]["filename"] == "rapport.pdf"

    def test_list_pagination(self, client, auth_headers):
        resp = client.get(
            "/api/documents?page=1&page_size=5", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["page"] == 1
        assert data["page_size"] == 5

    def test_list_no_auth(self, client):
        resp = client.get("/api/documents")
        assert resp.status_code == 401


class TestGetDocument:
    def test_get_document_success(self, client, auth_headers, document):
        resp = client.get(
            f"/api/documents/{document.id}", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["filename"] == "rapport.pdf"
        assert data["id"] == str(document.id)

    def test_get_document_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.get(
            f"/api/documents/{fake_id}", headers=auth_headers
        )
        assert resp.status_code == 404

    def test_get_deleted_document_returns_404(self, client, auth_headers, document, db):
        document.is_deleted = True
        db.commit()
        resp = client.get(
            f"/api/documents/{document.id}", headers=auth_headers
        )
        assert resp.status_code == 404


class TestDeleteDocument:
    def test_delete_success(self, client, auth_headers, document, db):
        resp = client.delete(
            f"/api/documents/{document.id}", headers=auth_headers
        )
        assert resp.status_code == 204

        # Vérifier le soft-delete
        db.refresh(document)
        assert document.is_deleted is True

    def test_delete_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.delete(
            f"/api/documents/{fake_id}", headers=auth_headers
        )
        assert resp.status_code == 404

    def test_delete_already_deleted(self, client, auth_headers, document, db):
        document.is_deleted = True
        db.commit()
        resp = client.delete(
            f"/api/documents/{document.id}", headers=auth_headers
        )
        assert resp.status_code == 404


class TestDownloadDocument:
    @patch("app.api.documents.StorageService")
    def test_download_success(self, mock_storage_cls, client, auth_headers, document):
        mock_storage = MagicMock()
        mock_storage.presigned_url.return_value = "https://s3.local/signed-url"
        mock_storage_cls.return_value = mock_storage

        resp = client.get(
            f"/api/documents/{document.id}/download", headers=auth_headers
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["url"] == "https://s3.local/signed-url"
        assert data["filename"] == "rapport.pdf"

    def test_download_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.get(
            f"/api/documents/{fake_id}/download", headers=auth_headers
        )
        assert resp.status_code == 404


class TestStartAudit:
    @patch("app.api.documents.run_audit")
    def test_start_audit_success(self, mock_run_audit, client, auth_headers, document):
        mock_task = MagicMock()
        mock_task.id = "celery-task-123"
        mock_run_audit.delay.return_value = mock_task

        resp = client.post(
            f"/api/documents/{document.id}/audit", headers=auth_headers
        )
        assert resp.status_code == 202
        data = resp.json()
        assert data["status"] == "PENDING"
        assert "audit_id" in data

        # Vérifier que Celery a été appelé
        mock_run_audit.delay.assert_called_once()

    def test_start_audit_document_not_found(self, client, auth_headers):
        fake_id = uuid.uuid4()
        resp = client.post(
            f"/api/documents/{fake_id}/audit", headers=auth_headers
        )
        assert resp.status_code == 404


class TestTenantIsolation:
    """Vérifie qu'un utilisateur ne peut pas accéder aux documents d'une autre org."""

    def test_cannot_access_other_org_document(self, client, db, document):
        from app.models.organization import Organization
        from app.models.user import User
        from app.services.auth_service import hash_password, create_access_token

        # Créer une deuxième org + user
        other_org = Organization(name="Other Corp")
        db.add(other_org)
        db.flush()
        other_user = User(
            email="bob@other.com",
            password_hash=hash_password("password"),
            full_name="Bob",
            role="admin",
            organization_id=other_org.id,
        )
        db.add(other_user)
        db.commit()
        db.refresh(other_user)

        other_token = create_access_token(other_user.id, other_org.id)
        other_headers = {"Authorization": f"Bearer {other_token}"}

        # Tenter d'accéder au document de la première org
        resp = client.get(
            f"/api/documents/{document.id}", headers=other_headers
        )
        assert resp.status_code == 404
