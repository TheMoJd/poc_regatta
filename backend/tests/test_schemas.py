"""
Tests de validation des schemas Pydantic.

Vérifie que les schemas acceptent les données valides
et rejettent les données invalides.
"""

import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserResponse,
)
from app.schemas.document import (
    DocumentResponse,
    DocumentListResponse,
    DocumentUploadResponse,
)
from app.schemas.audit import (
    AuditStartResponse,
    AuditProgressResponse,
    AuditResponse,
    AuditReportResponse,
    AuditListResponse,
    AuditPdfResponse,
)


# ---------------------------------------------------------------------------
# Auth schemas
# ---------------------------------------------------------------------------


class TestRegisterRequest:
    def test_valid(self):
        req = RegisterRequest(
            email="test@example.com",
            password="Secret123",
            full_name="Test User",
            organization_name="Test Org",
        )
        assert req.email == "test@example.com"

    def test_invalid_email(self):
        with pytest.raises(ValidationError):
            RegisterRequest(
                email="not-an-email",
                password="Secret123",
                full_name="Test",
                organization_name="Org",
            )

    def test_missing_password(self):
        with pytest.raises(ValidationError):
            RegisterRequest(
                email="test@example.com",
                full_name="Test",
                organization_name="Org",
            )


class TestLoginRequest:
    def test_valid(self):
        req = LoginRequest(email="user@test.com", password="pw123")
        assert req.email == "user@test.com"

    def test_invalid_email(self):
        with pytest.raises(ValidationError):
            LoginRequest(email="bad", password="pw123")


class TestTokenResponse:
    def test_defaults(self):
        resp = TokenResponse(access_token="abc", refresh_token="def")
        assert resp.token_type == "bearer"


class TestUserResponse:
    def test_valid(self):
        uid = uuid.uuid4()
        oid = uuid.uuid4()
        resp = UserResponse(
            id=uid,
            email="a@b.com",
            full_name="A B",
            role="admin",
            organization_id=oid,
            organization_name="Org",
        )
        assert resp.id == uid
        assert resp.role == "admin"

    def test_full_name_optional(self):
        resp = UserResponse(
            id=uuid.uuid4(),
            email="a@b.com",
            full_name=None,
            role="member",
            organization_id=uuid.uuid4(),
            organization_name="Org",
        )
        assert resp.full_name is None


# ---------------------------------------------------------------------------
# Document schemas
# ---------------------------------------------------------------------------


class TestDocumentResponse:
    def test_valid(self):
        resp = DocumentResponse(
            id=uuid.uuid4(),
            filename="test.pdf",
            file_size=1024,
            page_count=5,
            created_at=datetime.now(timezone.utc),
            audit_count=2,
        )
        assert resp.filename == "test.pdf"
        assert resp.audit_count == 2

    def test_optional_fields(self):
        resp = DocumentResponse(
            id=uuid.uuid4(),
            filename="test.pdf",
            file_size=None,
            page_count=None,
            created_at=datetime.now(timezone.utc),
        )
        assert resp.file_size is None
        assert resp.page_count is None
        assert resp.audit_count == 0  # default


class TestDocumentUploadResponse:
    def test_valid(self):
        resp = DocumentUploadResponse(
            id=uuid.uuid4(),
            filename="rapport.pdf",
            file_size=2048,
        )
        assert resp.file_size == 2048


class TestDocumentListResponse:
    def test_valid(self):
        resp = DocumentListResponse(
            documents=[], total=0, page=1, page_size=20
        )
        assert resp.total == 0
        assert resp.page == 1


# ---------------------------------------------------------------------------
# Audit schemas
# ---------------------------------------------------------------------------


class TestAuditStartResponse:
    def test_valid(self):
        resp = AuditStartResponse(
            audit_id=uuid.uuid4(), status="PENDING"
        )
        assert resp.status == "PENDING"


class TestAuditProgressResponse:
    def test_valid(self):
        resp = AuditProgressResponse(
            id=uuid.uuid4(),
            status="PROCESSING",
            progress=45,
            current_page=3,
            total_pages=7,
        )
        assert resp.progress == 45


class TestAuditResponse:
    def test_valid_with_all_fields(self):
        resp = AuditResponse(
            id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            status="COMPLETED",
            progress=100,
            current_page=5,
            total_pages=5,
            error_message=None,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            anomaly_count=3,
        )
        assert resp.anomaly_count == 3

    def test_optional_fields(self):
        resp = AuditResponse(
            id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            status="FAILED",
            progress=50,
            current_page=2,
            total_pages=5,
            error_message="Timeout",
            started_at=datetime.now(timezone.utc),
            completed_at=None,
        )
        assert resp.completed_at is None
        assert resp.anomaly_count == 0


class TestAuditReportResponse:
    def test_valid(self):
        resp = AuditReportResponse(
            id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            status="COMPLETED",
            report={"pages": [], "summary": {}},
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )
        assert resp.report is not None

    def test_report_can_be_none(self):
        resp = AuditReportResponse(
            id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            status="FAILED",
            report=None,
            started_at=datetime.now(timezone.utc),
            completed_at=None,
        )
        assert resp.report is None


class TestAuditPdfResponse:
    def test_defaults(self):
        resp = AuditPdfResponse(url="https://s3.local/file.pdf")
        assert resp.expires_in == 3600

    def test_custom_expires(self):
        resp = AuditPdfResponse(url="https://s3.local/file.pdf", expires_in=7200)
        assert resp.expires_in == 7200


class TestAuditListResponse:
    def test_valid(self):
        resp = AuditListResponse(
            audits=[], total=0, page=1, page_size=20
        )
        assert resp.audits == []
