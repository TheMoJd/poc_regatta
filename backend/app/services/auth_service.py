"""
Service d'authentification — création de tokens JWT et hashing de mots de passe.
"""

import uuid
from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.models.organization import Organization
from app.models.user import User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _truncate_for_bcrypt(password: str) -> str:
    """Bcrypt a une limite de 72 bytes. Tronque proprement pour éviter l'erreur passlib."""
    return password.encode("utf-8")[:72].decode("utf-8", errors="ignore")


def hash_password(password: str) -> str:
    return pwd_context.hash(_truncate_for_bcrypt(password))


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(_truncate_for_bcrypt(plain_password), hashed_password)


def create_access_token(user_id: uuid.UUID, org_id: uuid.UUID) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {
        "sub": str(user_id),
        "org_id": str(org_id),
        "type": "access",
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: uuid.UUID, org_id: uuid.UUID) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS
    )
    payload = {
        "sub": str(user_id),
        "org_id": str(org_id),
        "type": "refresh",
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def register_user(
    db: Session,
    email: str,
    password: str,
    full_name: str,
    organization_name: str,
) -> User:
    """Crée une organization + un user admin."""
    # Vérifier que l'email n'existe pas déjà
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise ValueError("Un compte avec cet email existe déjà")

    # Créer l'organisation
    org = Organization(name=organization_name)
    db.add(org)
    db.flush()  # Pour obtenir org.id

    # Créer l'utilisateur admin
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=full_name,
        role="admin",
        organization_id=org.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Vérifie email + password, retourne le User ou None."""
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        return None
    if not user.is_active:
        return None
    return user
