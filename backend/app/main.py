"""
FastAPI application — point d'entrée principal.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Regatta — Financial Audit API",
    version="1.0.0",
    description="API pour l'audit automatisé de documents financiers.",
)

# CORS — autoriser le frontend Next.js en dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    """Endpoint de santé pour le monitoring."""
    return {"status": "ok"}
