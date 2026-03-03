"""
Orchestrateur du pipeline d'audit financier.

Connecte l'extraction OCR (Mistral) aux agents d'audit (Gemini)
selon un pipeline séquentiel : PDF → Extraction → Audit → Rapport.
"""

import logging
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.utils import extract_table_markdown
from src.extractors.mistral_client import MistralOCRClient
from src.agents.maths_auditor import MathsAuditor, MathsAuditResult

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Dataclasses de sortie (conformes SPECIFICATIONS.md §5.1)
# ──────────────────────────────────────────────

@dataclass
class Anomaly:
    """Une anomalie détectée par un agent d'audit."""
    id: str
    category: str       # "MATH", "SEMANTIC", "CROSS_REF"
    severity: str       # "CRITICAL", "HIGH", "LOW_CONFIDENCE"
    description: str
    context: str        # ex: "page1_table1"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PageAuditResult:
    """Résultat d'audit pour une page du document."""
    page_number: int
    status: str                         # "CLEAN" | "FLAGGED" | "UNREADABLE"
    anomalies: List[Anomaly] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "page_number": self.page_number,
            "status": self.status,
            "anomalies": [a.to_dict() for a in self.anomalies],
        }


@dataclass
class AuditReport:
    """Rapport d'audit complet du document."""
    document_id: str
    audit_date: str
    pages: List[PageAuditResult] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "document_id": self.document_id,
            "audit_date": self.audit_date,
            "pages": [p.to_dict() for p in self.pages],
            "summary": self.summary,
        }


# ──────────────────────────────────────────────
# Orchestrateur
# ──────────────────────────────────────────────

class AuditOrchestrator:
    """
    Orchestre le pipeline complet : PDF → OCR → Agents → Rapport.

    Pipeline séquentiel :
    1. Extraction OCR via MistralOCRClient
    2. Pour chaque page/table → MathsAuditor (futur: Semantic, CrossCheck)
    3. Compilation du rapport standardisé
    """

    def __init__(
        self,
        mistral_api_key: Optional[str] = None,
        gemini_api_key: Optional[str] = None,
    ):
        self.ocr_client = MistralOCRClient(api_key=mistral_api_key)
        self.maths_auditor = MathsAuditor(api_key=gemini_api_key)
        self._error_counter = 0

    # ── Points d'entrée publics ──────────────────

    def audit_pdf(self, pdf_path: str) -> AuditReport:
        """
        Audite un PDF depuis un chemin local.

        Args:
            pdf_path: Chemin vers le fichier PDF

        Returns:
            AuditReport avec les résultats de l'audit
        """
        extraction = self.ocr_client.extract_from_file(pdf_path)
        doc_id = Path(pdf_path).stem
        return self._run_pipeline(extraction, doc_id)

    def audit_pdf_bytes(self, file_bytes: bytes, filename: str) -> AuditReport:
        """
        Audite un PDF depuis des bytes (upload Streamlit).

        Args:
            file_bytes: Contenu brut du PDF
            filename: Nom du fichier original

        Returns:
            AuditReport avec les résultats de l'audit
        """
        extraction = self.ocr_client.extract_from_bytes(file_bytes, filename)
        doc_id = Path(filename).stem
        return self._run_pipeline(extraction, doc_id)

    # ── Pipeline interne ─────────────────────────

    def _run_pipeline(self, extraction: Dict[str, Any], doc_id: str) -> AuditReport:
        """
        Exécute le pipeline d'audit sur un résultat d'extraction.

        Args:
            extraction: Résultat de MistralOCRClient (dict avec pages, tables, etc.)
            doc_id: Identifiant du document

        Returns:
            AuditReport compilé
        """
        self._error_counter = 0

        # Extraction échouée → tout le document est UNREADABLE
        if extraction["status"] == "error":
            logger.error("Extraction OCR échouée: %s", extraction.get("error"))
            return self._build_error_report(doc_id, extraction.get("error", "Unknown"))

        # Auditer chaque page
        page_results = []
        for page_data in extraction["pages"]:
            page_result = self._audit_page(page_data)
            page_results.append(page_result)

        return self._compile_report(doc_id, page_results)

    def _audit_page(self, page_data: Dict[str, Any]) -> PageAuditResult:
        """
        Audite toutes les tables d'une page.

        Si une table provoque une erreur API, la page est marquée
        UNREADABLE pour cette table mais le pipeline continue.
        """
        page_num = page_data["page_number"]
        anomalies: List[Anomaly] = []

        tables = page_data.get("tables", [])
        if not tables:
            return PageAuditResult(page_number=page_num, status="CLEAN")

        for table in tables:
            table_id = table.get("table_id", f"page{page_num}_unknown")
            table_md = extract_table_markdown(table.get("content", ""))

            if not table_md:
                logger.warning("Table %s vide, skip", table_id)
                continue

            try:
                result = self.maths_auditor.audit_table(table_md, table_id)
                anomalies.extend(self._convert_maths_errors(result))
            except Exception as e:
                logger.error("Erreur audit table %s: %s", table_id, e)
                anomalies.append(Anomaly(
                    id=self._next_error_id(),
                    category="SYSTEM",
                    severity="UNREADABLE",
                    description=f"Erreur lors de l'audit: {e}",
                    context=table_id,
                ))

        status = "FLAGGED" if anomalies else "CLEAN"
        return PageAuditResult(
            page_number=page_num, status=status, anomalies=anomalies
        )

    def _convert_maths_errors(self, result: MathsAuditResult) -> List[Anomaly]:
        """
        Convertit les erreurs du MathsAuditor vers le format Anomaly.

        Le MathsAuditor retourne des dicts {"type", "description", "severity"}.
        On les mappe vers le format standardisé des specs.
        """
        anomalies = []
        for error in result.errors_found:
            severity_map = {"high": "CRITICAL", "medium": "HIGH", "low": "LOW_CONFIDENCE"}
            anomalies.append(Anomaly(
                id=self._next_error_id(),
                category="MATH",
                severity=severity_map.get(error.get("severity", "high"), "HIGH"),
                description=error.get("description", "Erreur de calcul"),
                context=result.table_id,
            ))
        return anomalies

    # ── Construction du rapport ───────────────────

    def _compile_report(
        self, doc_id: str, page_results: List[PageAuditResult]
    ) -> AuditReport:
        """Assemble le rapport final avec un résumé."""
        total_anomalies = sum(len(p.anomalies) for p in page_results)
        pages_flagged = sum(1 for p in page_results if p.status == "FLAGGED")
        pages_clean = sum(1 for p in page_results if p.status == "CLEAN")
        pages_unreadable = sum(1 for p in page_results if p.status == "UNREADABLE")

        return AuditReport(
            document_id=doc_id,
            audit_date=datetime.now().strftime("%Y-%m-%d"),
            pages=page_results,
            summary={
                "total_pages": len(page_results),
                "total_anomalies": total_anomalies,
                "pages_flagged": pages_flagged,
                "pages_clean": pages_clean,
                "pages_unreadable": pages_unreadable,
            },
        )

    def _build_error_report(self, doc_id: str, error_msg: str) -> AuditReport:
        """Construit un rapport quand l'extraction OCR a échoué."""
        return AuditReport(
            document_id=doc_id,
            audit_date=datetime.now().strftime("%Y-%m-%d"),
            pages=[
                PageAuditResult(
                    page_number=0,
                    status="UNREADABLE",
                    anomalies=[Anomaly(
                        id=self._next_error_id(),
                        category="SYSTEM",
                        severity="CRITICAL",
                        description=f"Extraction OCR échouée: {error_msg}",
                        context="document",
                    )],
                )
            ],
            summary={
                "total_pages": 0,
                "total_anomalies": 1,
                "pages_flagged": 0,
                "pages_clean": 0,
                "pages_unreadable": 1,
            },
        )

    def _next_error_id(self) -> str:
        """Génère un identifiant unique incrémental pour chaque anomalie."""
        self._error_counter += 1
        return f"err_{self._error_counter}"
