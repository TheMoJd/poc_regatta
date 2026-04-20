"""
FastAPI application — point d'entrée principal.
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, documents, audits

app = FastAPI(
    title="Redline AI — Financial Audit API",
    version="1.0.0",
    description="API pour l'audit automatisé de documents financiers.",
)

# CORS — origines autorisées (dev + prod)
cors_origins = [
    "http://localhost:3000",
    "http://localhost:3001",  # Si le port 3000 est occupé
]
# En prod, ajouter l'URL du frontend Render via env var
frontend_url = os.getenv("FRONTEND_URL")
if frontend_url:
    cors_origins.append(frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(audits.router)


@app.get("/api/health")
def health_check():
    """Endpoint de santé pour le monitoring."""
    return {"status": "ok"}
