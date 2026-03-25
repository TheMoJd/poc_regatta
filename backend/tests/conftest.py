"""
Fixtures partagées pour les tests du backend.

Utilise SQLite in-memory pour isoler les tests de PostgreSQL.
Fournit un TestClient FastAPI avec une BDD propre par test.
"""

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, event, JSON
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import JSONB
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.main import app
from app.models.organization import Organization
from app.models.user import User
from app.models.document import Document
from app.models.audit import Audit
from app.models.anomaly import Anomaly
from app.services.auth_service import hash_password, create_access_token


# ---------------------------------------------------------------------------
# Base de données SQLite in-memory
# ---------------------------------------------------------------------------

SQLALCHEMY_TEST_URL = "sqlite:///file::memory:?cache=shared&uri=true"

engine = create_engine(
    SQLALCHEMY_TEST_URL,
    connect_args={"check_same_thread": False},
)

# SQLite ne supporte pas JSONB — on le remplace par JSON pour les tests
# Ce listener intercepte la compilation et redirige JSONB → JSON
from sqlalchemy import event as sa_event

@sa_event.listens_for(engine, "connect")
def _register_jsonb_adapter(dbapi_conn, connection_record):
    pass  # Le remplacement se fait au niveau du type compiler ci-dessous

# Monkey-patch : forcer SQLAlchemy à compiler JSONB comme JSON pour SQLite
from sqlalchemy.dialects.sqlite import base as sqlite_base
sqlite_base.SQLiteTypeCompiler.visit_JSONB = sqlite_base.SQLiteTypeCompiler.visit_JSON


# SQLite ne supporte pas les schemas par défaut — on active le WAL et FK
@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn, connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def setup_database():
    """Crée toutes les tables avant chaque test, les supprime après."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db():
    """Session BDD de test."""
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db):
    """TestClient FastAPI avec override de la dépendance get_db."""

    def _override_get_db():
        try:
            yield db
        finally:
            pass  # on ne ferme pas ici, c'est la fixture db qui gère

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helpers — données de test
# ---------------------------------------------------------------------------

TEST_PASSWORD = "SecureP@ss123"
TEST_EMAIL = "alice@example.com"
TEST_ORG_NAME = "Acme Corp"


@pytest.fixture()
def org(db) -> Organization:
    """Organisation de test."""
    organization = Organization(name=TEST_ORG_NAME)
    db.add(organization)
    db.commit()
    db.refresh(organization)
    return organization


@pytest.fixture()
def user(db, org) -> User:
    """Utilisateur admin de test."""
    u = User(
        email=TEST_EMAIL,
        password_hash=hash_password(TEST_PASSWORD),
        full_name="Alice Martin",
        role="admin",
        organization_id=org.id,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture()
def access_token(user) -> str:
    """JWT access token valide pour l'utilisateur de test."""
    return create_access_token(user.id, user.organization_id)


@pytest.fixture()
def auth_headers(access_token) -> dict:
    """Headers Authorization pour les requêtes authentifiées."""
    return {"Authorization": f"Bearer {access_token}"}


@pytest.fixture()
def document(db, user) -> Document:
    """Document de test en BDD."""
    doc = Document(
        filename="rapport.pdf",
        file_size=1024,
        storage_key=f"documents/{user.organization_id}/{uuid.uuid4()}/original.pdf",
        organization_id=user.organization_id,
        uploaded_by=user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


@pytest.fixture()
def audit(db, user, document) -> Audit:
    """Audit de test en BDD (status PENDING)."""
    a = Audit(
        document_id=document.id,
        organization_id=user.organization_id,
        started_by=user.id,
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@pytest.fixture()
def completed_audit(db, user, document) -> Audit:
    """Audit terminé avec report_json et annotated_pdf_key."""
    a = Audit(
        document_id=document.id,
        organization_id=user.organization_id,
        started_by=user.id,
        status="COMPLETED",
        progress=100,
        total_pages=3,
        current_page=3,
        report_json={
            "document_id": str(document.id),
            "total_pages": 3,
            "pages": [],
            "summary": {"total_anomalies": 0},
        },
        annotated_pdf_key=f"audits/{user.organization_id}/test/annotated.pdf",
        completed_at=datetime.now(timezone.utc),
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@pytest.fixture()
def anomaly(db, completed_audit) -> Anomaly:
    """Anomalie de test liée à un audit terminé."""
    an = Anomaly(
        audit_id=completed_audit.id,
        category="MATH",
        severity="CRITICAL",
        description="Total de la colonne ne correspond pas à la somme des lignes",
        context="page1_table1",
        page_number=1,
        search_terms=["123", "456"],
    )
    db.add(an)
    db.commit()
    db.refresh(an)
    return an
