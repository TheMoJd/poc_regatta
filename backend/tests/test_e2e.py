"""
Tests End-to-End — scénarios complets multi-étapes.

Simule le parcours réel d'un utilisateur :
  Register → Login → Upload → Audit → Progress → Report → PDF annoté.

Tous les services externes (S3, Mistral, Gemini) sont mockés.
La BDD est SQLite in-memory (via conftest.py).
"""

import io
import uuid
from dataclasses import dataclass, field
from unittest.mock import MagicMock, patch

from app.models.anomaly import Anomaly as AnomalyModel
from app.models.audit import Audit

# ---------------------------------------------------------------------------
# Helpers — simuler les objets du pipeline d'audit
# ---------------------------------------------------------------------------


@dataclass
class FakeAnomaly:
    id: str = "err_1"
    category: str = "MATH"
    severity: str = "CRITICAL"
    description: str = "Total ligne Revenue : attendu 1000, affiché 1100"
    context: str = "page1_table1"
    page_number: int = 1
    search_terms: list = field(default_factory=lambda: ["Revenue", "1100"])


@dataclass
class FakeCrossAnomaly:
    id: str = "err_2"
    category: str = "CROSS_REF"
    severity: str = "CRITICAL"
    description: str = "EBITDA incohérent entre page 1 et page 3"
    context: str = "page1,page3"
    page_number: int = 1
    search_terms: list = field(default_factory=lambda: ["EBITDA"])


@dataclass
class FakePageResult:
    page_number: int = 1
    status: str = "FLAGGED"
    anomalies: list = field(default_factory=list)


@dataclass
class FakeReport:
    document_id: str = "doc-123"
    audit_date: str = "2026-03-25"
    pages: list = field(default_factory=list)
    cross_slide_anomalies: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    def to_dict(self):
        return {
            "document_id": self.document_id,
            "audit_date": self.audit_date,
            "pages": [
                {
                    "page_number": p.page_number,
                    "status": p.status,
                    "anomalies": [
                        {
                            "id": a.id,
                            "category": a.category,
                            "severity": a.severity,
                            "description": a.description,
                            "context": a.context,
                            "page_number": a.page_number,
                            "search_terms": a.search_terms,
                        }
                        for a in p.anomalies
                    ],
                }
                for p in self.pages
            ],
            "cross_slide_anomalies": [
                {
                    "id": a.id,
                    "category": a.category,
                    "severity": a.severity,
                    "description": a.description,
                    "context": a.context,
                    "page_number": a.page_number,
                    "search_terms": a.search_terms,
                }
                for a in self.cross_slide_anomalies
            ],
            "summary": self.summary,
        }


def _build_fake_report_with_anomalies():
    """Crée un rapport réaliste avec anomalies maths + cross-slide."""
    math_anomaly = FakeAnomaly()
    cross_anomaly = FakeCrossAnomaly()
    return FakeReport(
        pages=[
            FakePageResult(
                page_number=1,
                status="FLAGGED",
                anomalies=[math_anomaly],
            ),
            FakePageResult(page_number=2, status="CLEAN", anomalies=[]),
            FakePageResult(page_number=3, status="CLEAN", anomalies=[]),
        ],
        cross_slide_anomalies=[cross_anomaly],
        summary={
            "total_pages": 3,
            "total_anomalies": 2,
            "pages_flagged": 1,
            "pages_clean": 2,
            "pages_unreadable": 0,
            "cross_slide_anomalies": 1,
        },
    )


# ---------------------------------------------------------------------------
# E2E : Parcours complet utilisateur
# ---------------------------------------------------------------------------


class TestE2EFullUserJourney:
    """
    Scénario complet :
    1. Register un nouveau compte
    2. Login → obtenir un token
    3. Upload un PDF
    4. Lancer un audit
    5. Vérifier la progression
    6. Simuler la complétion de l'audit
    7. Récupérer le rapport
    8. Récupérer le PDF annoté
    """

    @patch("app.api.audits.StorageService")
    @patch("app.api.documents.StorageService")
    @patch("app.api.documents.run_audit")
    def test_full_journey(
        self, mock_run_audit, mock_doc_storage_cls, mock_audit_storage_cls, client, db
    ):
        # ── 1. Register ──
        resp = client.post(
            "/api/auth/register",
            json={
                "email": "jean@startup.com",
                "password": "MonSuperMdp123!",
                "full_name": "Jean Dupont",
                "organization_name": "Startup Finance",
            },
        )
        assert resp.status_code == 201
        user_data = resp.json()
        assert user_data["email"] == "jean@startup.com"
        assert user_data["organization_name"] == "Startup Finance"
        user_data["id"]
        org_id = user_data["organization_id"]

        # ── 2. Login ──
        resp = client.post(
            "/api/auth/login",
            data={
                "username": "jean@startup.com",
                "password": "MonSuperMdp123!",
            },
        )
        assert resp.status_code == 200
        tokens = resp.json()
        assert "access_token" in tokens
        assert "refresh_token" in tokens
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        # ── 3. Vérifier /me ──
        resp = client.get("/api/auth/me", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["email"] == "jean@startup.com"

        # ── 4. Upload un PDF ──
        mock_doc_storage_cls.return_value = MagicMock()
        pdf_content = b"%PDF-1.4 fake financial report content"
        resp = client.post(
            "/api/documents/upload",
            headers=headers,
            files={"file": ("rapport_Q4.pdf", io.BytesIO(pdf_content), "application/pdf")},
        )
        assert resp.status_code == 201
        doc_data = resp.json()
        document_id = doc_data["id"]
        assert doc_data["filename"] == "rapport_Q4.pdf"

        # ── 5. Vérifier le document dans la liste ──
        resp = client.get("/api/documents", headers=headers)
        assert resp.status_code == 200
        docs = resp.json()
        assert docs["total"] == 1
        assert docs["documents"][0]["id"] == document_id

        # ── 6. Lancer un audit ──
        mock_task = MagicMock()
        mock_task.id = "celery-task-abc"
        mock_run_audit.delay.return_value = mock_task

        resp = client.post(f"/api/documents/{document_id}/audit", headers=headers)
        assert resp.status_code == 202
        audit_data = resp.json()
        audit_id = audit_data["audit_id"]
        assert audit_data["status"] == "PENDING"
        mock_run_audit.delay.assert_called_once()

        # ── 7. Vérifier la progression (toujours PENDING) ──
        resp = client.get(f"/api/audits/{audit_id}/progress", headers=headers)
        assert resp.status_code == 200
        progress = resp.json()
        assert progress["status"] == "PENDING"
        assert progress["progress"] == 0

        # ── 8. Simuler la complétion de l'audit en BDD ──
        report = _build_fake_report_with_anomalies()
        audit_obj = db.query(Audit).filter(Audit.id == uuid.UUID(audit_id)).first()
        audit_obj.status = "COMPLETED"
        audit_obj.progress = 100
        audit_obj.total_pages = 3
        audit_obj.current_page = 3
        audit_obj.report_json = report.to_dict()
        audit_obj.annotated_pdf_key = f"audits/{org_id}/{audit_id}/annotated.pdf"

        # Écrire les anomalies dénormalisées
        for page in report.pages:
            for a in page.anomalies:
                db.add(
                    AnomalyModel(
                        audit_id=audit_obj.id,
                        category=a.category,
                        severity=a.severity,
                        description=a.description,
                        context=a.context,
                        page_number=a.page_number,
                        search_terms=a.search_terms,
                    )
                )
        for a in report.cross_slide_anomalies:
            db.add(
                AnomalyModel(
                    audit_id=audit_obj.id,
                    category=a.category,
                    severity=a.severity,
                    description=a.description,
                    context=a.context,
                    page_number=a.page_number,
                    search_terms=a.search_terms,
                )
            )
        db.commit()

        # ── 9. Vérifier la progression (COMPLETED) ──
        resp = client.get(f"/api/audits/{audit_id}/progress", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "COMPLETED"
        assert resp.json()["progress"] == 100

        # ── 10. Récupérer le rapport complet ──
        resp = client.get(f"/api/audits/{audit_id}/report", headers=headers)
        assert resp.status_code == 200
        report_data = resp.json()
        assert report_data["status"] == "COMPLETED"
        assert report_data["report"] is not None
        assert report_data["report"]["summary"]["total_anomalies"] == 2
        assert len(report_data["report"]["pages"]) == 3
        assert len(report_data["report"]["cross_slide_anomalies"]) == 1

        # ── 11. Récupérer le détail de l'audit (avec anomaly_count) ──
        resp = client.get(f"/api/audits/{audit_id}", headers=headers)
        assert resp.status_code == 200
        audit_detail = resp.json()
        assert audit_detail["anomaly_count"] == 2
        assert audit_detail["status"] == "COMPLETED"

        # ── 12. Récupérer le PDF annoté ──
        mock_audit_storage = MagicMock()
        mock_audit_storage.presigned_url.return_value = "https://s3.local/annotated.pdf"
        mock_audit_storage_cls.return_value = mock_audit_storage

        resp = client.get(f"/api/audits/{audit_id}/pdf", headers=headers)
        assert resp.status_code == 200
        assert "url" in resp.json()

        # ── 13. L'audit apparaît dans la liste ──
        resp = client.get("/api/audits", headers=headers)
        assert resp.status_code == 200
        audits = resp.json()
        assert audits["total"] == 1
        assert audits["audits"][0]["id"] == audit_id

        # ── 14. Refresh token fonctionne ──
        resp = client.post(
            "/api/auth/refresh",
            json={
                "refresh_token": tokens["refresh_token"],
            },
        )
        assert resp.status_code == 200
        new_tokens = resp.json()
        # Tokens issued within the same second are identical, so check validity instead.
        resp = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
        )
        assert resp.status_code == 200


class TestE2EMultipleAuditsOnSameDocument:
    """Vérifie qu'on peut lancer plusieurs audits sur le même document."""

    @patch("app.api.documents.StorageService")
    @patch("app.api.documents.run_audit")
    def test_two_audits_same_document(
        self, mock_run_audit, mock_storage_cls, client, auth_headers, document
    ):
        mock_storage_cls.return_value = MagicMock()
        mock_task = MagicMock()
        mock_task.id = "celery-task-1"
        mock_run_audit.delay.return_value = mock_task

        # Premier audit
        resp1 = client.post(f"/api/documents/{document.id}/audit", headers=auth_headers)
        assert resp1.status_code == 202
        audit_id_1 = resp1.json()["audit_id"]

        # Deuxième audit
        mock_task.id = "celery-task-2"
        resp2 = client.post(f"/api/documents/{document.id}/audit", headers=auth_headers)
        assert resp2.status_code == 202
        audit_id_2 = resp2.json()["audit_id"]

        assert audit_id_1 != audit_id_2
        assert mock_run_audit.delay.call_count == 2

        # Les deux audits apparaissent dans la liste
        resp = client.get("/api/audits", headers=auth_headers)
        assert resp.json()["total"] == 2


class TestE2EDocumentLifecycle:
    """Upload → Consulter → Supprimer → Vérifier suppression."""

    @patch("app.api.documents.StorageService")
    def test_document_lifecycle(self, mock_storage_cls, client, auth_headers, db):
        mock_storage_cls.return_value = MagicMock()

        # Upload
        resp = client.post(
            "/api/documents/upload",
            headers=auth_headers,
            files={"file": ("q1.pdf", io.BytesIO(b"%PDF-1.4 Q1"), "application/pdf")},
        )
        assert resp.status_code == 201
        doc_id = resp.json()["id"]

        # Consulter
        resp = client.get(f"/api/documents/{doc_id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["filename"] == "q1.pdf"

        # Supprimer
        resp = client.delete(f"/api/documents/{doc_id}", headers=auth_headers)
        assert resp.status_code == 204

        # Vérifier suppression : GET retourne 404
        resp = client.get(f"/api/documents/{doc_id}", headers=auth_headers)
        assert resp.status_code == 404

        # Vérifier suppression : n'apparaît plus dans la liste
        resp = client.get("/api/documents", headers=auth_headers)
        assert resp.json()["total"] == 0

        # La re-suppression retourne aussi 404
        resp = client.delete(f"/api/documents/{doc_id}", headers=auth_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# E2E : Isolation tenant complète
# ---------------------------------------------------------------------------


class TestE2ETenantIsolation:
    """
    Deux organisations séparées ne peuvent voir ni les documents,
    ni les audits, ni les anomalies de l'autre.
    """

    @patch("app.api.documents.StorageService")
    @patch("app.api.documents.run_audit")
    def test_full_tenant_isolation(self, mock_run_audit, mock_storage_cls, client, db):
        mock_storage_cls.return_value = MagicMock()
        mock_task = MagicMock()
        mock_task.id = "task-1"
        mock_run_audit.delay.return_value = mock_task

        # ── Org A : register + login ──
        client.post(
            "/api/auth/register",
            json={
                "email": "alice@corp-a.com",
                "password": "PasswordA123!",
                "full_name": "Alice",
                "organization_name": "Corp A",
            },
        )
        resp = client.post(
            "/api/auth/login",
            data={
                "username": "alice@corp-a.com",
                "password": "PasswordA123!",
            },
        )
        headers_a = {"Authorization": f"Bearer {resp.json()['access_token']}"}

        # ── Org B : register + login ──
        client.post(
            "/api/auth/register",
            json={
                "email": "bob@corp-b.com",
                "password": "PasswordB456!",
                "full_name": "Bob",
                "organization_name": "Corp B",
            },
        )
        resp = client.post(
            "/api/auth/login",
            data={
                "username": "bob@corp-b.com",
                "password": "PasswordB456!",
            },
        )
        headers_b = {"Authorization": f"Bearer {resp.json()['access_token']}"}

        # ── Org A uploade un document ──
        resp = client.post(
            "/api/documents/upload",
            headers=headers_a,
            files={"file": ("secret_a.pdf", io.BytesIO(b"%PDF-1.4 A"), "application/pdf")},
        )
        doc_a_id = resp.json()["id"]

        # ── Org B uploade un document ──
        resp = client.post(
            "/api/documents/upload",
            headers=headers_b,
            files={"file": ("secret_b.pdf", io.BytesIO(b"%PDF-1.4 B"), "application/pdf")},
        )
        doc_b_id = resp.json()["id"]

        # ── Org A ne voit PAS le document de Org B ──
        resp = client.get(f"/api/documents/{doc_b_id}", headers=headers_a)
        assert resp.status_code == 404

        # ── Org B ne voit PAS le document de Org A ──
        resp = client.get(f"/api/documents/{doc_a_id}", headers=headers_b)
        assert resp.status_code == 404

        # ── Chaque org ne voit que ses propres documents ──
        resp = client.get("/api/documents", headers=headers_a)
        assert resp.json()["total"] == 1
        assert resp.json()["documents"][0]["filename"] == "secret_a.pdf"

        resp = client.get("/api/documents", headers=headers_b)
        assert resp.json()["total"] == 1
        assert resp.json()["documents"][0]["filename"] == "secret_b.pdf"

        # ── Org A lance un audit ──
        resp = client.post(f"/api/documents/{doc_a_id}/audit", headers=headers_a)
        assert resp.status_code == 202
        audit_a_id = resp.json()["audit_id"]

        # ── Org B ne peut PAS voir l'audit de Org A ──
        resp = client.get(f"/api/audits/{audit_a_id}", headers=headers_b)
        assert resp.status_code == 404

        resp = client.get(f"/api/audits/{audit_a_id}/progress", headers=headers_b)
        assert resp.status_code == 404

        # ── Org B ne peut PAS lancer un audit sur le doc de Org A ──
        resp = client.post(f"/api/documents/{doc_a_id}/audit", headers=headers_b)
        assert resp.status_code == 404

        # ── Org A ne peut PAS supprimer le document de Org B ──
        resp = client.delete(f"/api/documents/{doc_b_id}", headers=headers_a)
        assert resp.status_code == 404

        # ── Chaque org ne voit que ses propres audits ──
        resp = client.get("/api/audits", headers=headers_a)
        assert resp.json()["total"] == 1

        resp = client.get("/api/audits", headers=headers_b)
        assert resp.json()["total"] == 0


# ---------------------------------------------------------------------------
# E2E : Edge cases auth
# ---------------------------------------------------------------------------


class TestE2EAuthEdgeCases:
    """Scénarios limites d'authentification."""

    def test_expired_token_rejected(self, client, user):
        """Un token expiré est refusé."""
        from datetime import datetime, timedelta, timezone

        from app.config import settings
        from jose import jwt

        expired_token = jwt.encode(
            {
                "sub": str(user.id),
                "org_id": str(user.organization_id),
                "type": "access",
                "exp": datetime.now(timezone.utc) - timedelta(hours=1),
            },
            settings.JWT_SECRET,
            algorithm=settings.JWT_ALGORITHM,
        )
        resp = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert resp.status_code == 401

    def test_deactivated_user_cannot_access(self, client, auth_headers, user, db):
        """Un utilisateur désactivé est refusé même avec un token valide."""
        user.is_active = False
        db.commit()
        resp = client.get("/api/auth/me", headers=auth_headers)
        assert resp.status_code == 401

    def test_register_then_login_immediately(self, client):
        """Un nouveau compte peut se connecter immédiatement."""
        client.post(
            "/api/auth/register",
            json={
                "email": "new@test.com",
                "password": "TestMdp123!",
                "full_name": "New User",
                "organization_name": "New Org",
            },
        )
        resp = client.post(
            "/api/auth/login",
            data={
                "username": "new@test.com",
                "password": "TestMdp123!",
            },
        )
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    def test_access_token_cannot_refresh(self, client, access_token):
        """Un access token ne peut pas être utilisé pour refresh."""
        resp = client.post(
            "/api/auth/refresh",
            json={
                "refresh_token": access_token,
            },
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# E2E : Audit failure scenarios
# ---------------------------------------------------------------------------


class TestE2EAuditFailureScenarios:
    """Vérifie les cas d'erreur dans le flow d'audit."""

    def test_report_not_available_before_completion(self, client, auth_headers, audit):
        """Le rapport n'est pas disponible tant que l'audit n'est pas COMPLETED."""
        resp = client.get(f"/api/audits/{audit.id}/report", headers=auth_headers)
        assert resp.status_code == 409

    def test_pdf_not_available_before_completion(self, client, auth_headers, audit):
        """Le PDF annoté n'est pas disponible tant que l'audit n'est pas COMPLETED."""
        resp = client.get(f"/api/audits/{audit.id}/pdf", headers=auth_headers)
        assert resp.status_code == 409

    def test_failed_audit_visible_with_error_message(self, client, auth_headers, audit, db):
        """Un audit en échec montre le message d'erreur."""
        audit.status = "FAILED"
        audit.error_message = "Gemini API rate limit exceeded"
        db.commit()

        resp = client.get(f"/api/audits/{audit.id}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "FAILED"
        assert "rate limit" in data["error_message"]

    def test_upload_non_pdf_rejected(self, client, auth_headers):
        """Un fichier non-PDF est rejeté."""
        resp = client.post(
            "/api/documents/upload",
            headers=auth_headers,
            files={"file": ("doc.xlsx", io.BytesIO(b"excel content"), "application/vnd.ms-excel")},
        )
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# E2E : Health check
# ---------------------------------------------------------------------------


class TestE2EHealthCheck:
    def test_health_no_auth_required(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}
