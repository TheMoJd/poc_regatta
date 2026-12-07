"""
Orchestrateur du pipeline d'audit financier.

Connecte l'extraction OCR (Mistral) aux agents d'audit (Gemini)
avec parallélisation des appels API via ThreadPoolExecutor.
"""

import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.agents.cross_checker import CrossSlideAuditor, CrossSlideAuditResult
from app.core.agents.maths_auditor import MathsAuditor, MathsAuditResult
from app.core.agents.semantic_auditor import SemanticAuditor, SemanticAuditResult
from app.core.extractors.mistral_client import MistralOCRClient
from app.core.utils import extract_table_markdown

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Dataclasses de sortie (conformes SPECIFICATIONS.md §5.1)
# ──────────────────────────────────────────────


@dataclass
class Anomaly:
    """Une anomalie détectée par un agent d'audit."""

    id: str
    category: str  # "MATH", "SEMANTIC", "CROSS_REF"
    severity: str  # "CRITICAL", "HIGH", "LOW_CONFIDENCE"
    description: str
    context: str  # ex: "page1_table1"
    page_number: int = 0
    search_terms: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "severity": self.severity,
            "description": self.description,
            "context": self.context,
            "page_number": self.page_number,
            "search_terms": self.search_terms,
        }


@dataclass
class PageAuditResult:
    """Résultat d'audit pour une page du document."""

    page_number: int
    status: str  # "CLEAN" | "FLAGGED" | "UNREADABLE"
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
    cross_slide_anomalies: List[Anomaly] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "document_id": self.document_id,
            "audit_date": self.audit_date,
            "pages": [p.to_dict() for p in self.pages],
            "cross_slide_anomalies": [a.to_dict() for a in self.cross_slide_anomalies],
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
        preprocess_ocr: bool = False,
    ):
        self._mistral_api_key = mistral_api_key
        self._ocr_client: Optional[MistralOCRClient] = None
        self.maths_auditor = MathsAuditor(api_key=gemini_api_key)
        self.semantic_auditor = SemanticAuditor(api_key=gemini_api_key)
        self.cross_slide_auditor = CrossSlideAuditor(api_key=gemini_api_key)
        self.preprocess_ocr = preprocess_ocr
        self._error_counter = 0
        self._error_lock = threading.Lock()
        self.max_workers = 10  # Limite de requêtes API parallèles

    @property
    def ocr_client(self) -> MistralOCRClient:
        """Lazy init : le client OCR n'est créé que s'il est utilisé."""
        if self._ocr_client is None:
            self._ocr_client = MistralOCRClient(api_key=self._mistral_api_key)
        return self._ocr_client

    # ── Points d'entrée publics ──────────────────

    def audit_pdf(self, pdf_path: str) -> AuditReport:
        """
        Audite un PDF depuis un chemin local.

        Args:
            pdf_path: Chemin vers le fichier PDF

        Returns:
            AuditReport avec les résultats de l'audit
        """
        extraction = self.ocr_client.extract_from_file(pdf_path, preprocess=self.preprocess_ocr)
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
        t0 = time.perf_counter()
        extraction = self.ocr_client.extract_from_bytes(
            file_bytes, filename, preprocess=self.preprocess_ocr
        )
        logger.info("⏱ OCR terminé en %.1fs", time.perf_counter() - t0)
        doc_id = Path(filename).stem
        return self._run_pipeline(extraction, doc_id)

    def audit_extraction(
        self,
        extraction: Dict[str, Any],
        doc_id: str,
        page_callback=None,
    ) -> AuditReport:
        """
        Lance le pipeline d'audit sur des données déjà extraites (sans refaire l'OCR).

        Args:
            page_callback: Callable optionnel appelé avant chaque page.
                           Signature : page_callback(current: int, total: int)
        """
        return self._run_pipeline(extraction, doc_id, page_callback)

    # ── Pipeline interne ─────────────────────────

    def _run_pipeline(
        self,
        extraction: Dict[str, Any],
        doc_id: str,
        page_callback=None,
    ) -> AuditReport:
        """
        Exécute le pipeline d'audit avec parallélisation des appels API.

        Tous les appels Gemini (maths par table + sémantique par page) sont
        soumis en parallèle dans un seul ThreadPoolExecutor. Les résultats
        sont ensuite regroupés par page pour construire le rapport.

        Args:
            extraction: Résultat de MistralOCRClient (dict avec pages, tables, etc.)
            doc_id: Identifiant du document
            page_callback: Callable optionnel page_callback(current, total)

        Returns:
            AuditReport compilé
        """
        self._error_counter = 0
        t_pipeline_start = time.perf_counter()

        # Extraction échouée → tout le document est UNREADABLE
        if extraction["status"] == "error":
            logger.error("Extraction OCR échouée: %s", extraction.get("error"))
            return self._build_error_report(doc_id, extraction.get("error", "Unknown"))

        pages = extraction["pages"]
        total = len(pages)

        # Structure pour stocker les futures groupées par page
        page_tasks: Dict[int, Dict[str, Any]] = {}

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # ── Soumettre TOUTES les tâches en parallèle ──────
            for page_data in pages:
                page_num = page_data["page_number"]
                page_tasks[page_num] = {"maths": [], "semantic": None}

                tables = page_data.get("tables", [])

                # Maths : un appel par table
                for table in tables:
                    table_id = table.get("table_id", f"page{page_num}_unknown")
                    table_md = extract_table_markdown(table.get("content", ""))
                    if not table_md:
                        logger.warning("Table %s vide, skip", table_id)
                        continue
                    future = executor.submit(self._audit_single_table, table_md, table_id)
                    page_tasks[page_num]["maths"].append(future)

                # Sémantique : un appel par page
                full_page_md = self._build_full_page_md(page_data)
                if full_page_md.strip():
                    future = executor.submit(
                        self._audit_single_page_semantic, full_page_md, page_num
                    )
                    page_tasks[page_num]["semantic"] = future

            # Cross-slide : un seul appel sur tout le document, en parallèle
            full_document_md = "\n\n---\n\n".join(
                f"## Page {p['page_number']}\n\n{self._build_full_page_md(p)}" for p in pages
            )
            cross_slide_future = executor.submit(self._audit_cross_slide, full_document_md, doc_id)

            # ── Collecter les résultats page par page ─────────
            page_results = []
            completed = 0

            for page_data in pages:
                page_num = page_data["page_number"]
                tasks = page_tasks[page_num]
                anomalies: List[Anomaly] = []

                # Résultats maths (bloque jusqu'à complétion de chaque future)
                for future in tasks["maths"]:
                    anomalies.extend(future.result())

                # Résultat sémantique
                if tasks["semantic"]:
                    anomalies.extend(tasks["semantic"].result())

                real_anomalies = [a for a in anomalies if a.severity != "SYSTEM_ERROR"]
                status = "FLAGGED" if real_anomalies else "CLEAN"
                page_results.append(
                    PageAuditResult(page_number=page_num, status=status, anomalies=anomalies)
                )

                completed += 1
                if page_callback:
                    page_callback(completed, total)

            # Collecter les résultats cross-slide
            cross_slide_anomalies = cross_slide_future.result()

        report = self._compile_report(doc_id, page_results, cross_slide_anomalies)
        logger.info("⏱ Pipeline Gemini terminé en %.1fs", time.perf_counter() - t_pipeline_start)
        return report

    # ── Tâches unitaires (exécutées dans les threads) ──

    def _audit_single_table(self, table_md: str, table_id: str) -> List[Anomaly]:
        """Audite une table (maths). Appelée dans un thread du pool."""
        try:
            t0 = time.perf_counter()
            result = self.maths_auditor.audit_table(table_md, table_id)
            logger.info("⏱ Maths [%s] terminé en %.1fs", table_id, time.perf_counter() - t0)
            return self._convert_maths_errors(result)
        except Exception as e:
            logger.error("Erreur audit table %s: %s", table_id, e)
            return [
                Anomaly(
                    id=self._next_error_id(),
                    category="SYSTEM",
                    severity="SYSTEM_ERROR",
                    description="Audit maths indisponible (surcharge API). Les vérifications de calcul n'ont pas pu être effectuées pour ce tableau.",
                    context=table_id,
                )
            ]

    def _audit_single_page_semantic(self, full_page_md: str, page_num: int) -> List[Anomaly]:
        """Audite une page (sémantique). Appelée dans un thread du pool."""
        try:
            t0 = time.perf_counter()
            sem_result = self.semantic_auditor.audit_page(full_page_md, page_id=f"page{page_num}")
            logger.info("⏱ Semantic [page%s] terminé en %.1fs", page_num, time.perf_counter() - t0)
            return self._convert_semantic_findings(sem_result)
        except Exception as e:
            logger.error("Erreur audit sémantique page %s: %s", page_num, e)
            return [
                Anomaly(
                    id=self._next_error_id(),
                    category="SYSTEM",
                    severity="SYSTEM_ERROR",
                    description="Audit sémantique indisponible (surcharge API). Les vérifications sémantiques n'ont pas pu être effectuées pour cette page.",
                    context=f"page{page_num}",
                )
            ]

    def _audit_cross_slide(self, full_md: str, doc_id: str) -> List[Anomaly]:
        """Audite la cohérence inter-pages. Appelée dans un thread du pool."""
        try:
            t0 = time.perf_counter()
            result = self.cross_slide_auditor.audit_document(full_md, doc_id)
            logger.info("⏱ Cross-slide [%s] terminé en %.1fs", doc_id, time.perf_counter() - t0)
            return self._convert_cross_slide_findings(result)
        except Exception as e:
            logger.error("Erreur audit cross-slide %s: %s", doc_id, e)
            return [
                Anomaly(
                    id=self._next_error_id(),
                    category="SYSTEM",
                    severity="SYSTEM_ERROR",
                    description="Audit cross-slide indisponible (surcharge API). Les vérifications inter-pages n'ont pas pu être effectuées.",
                    context=doc_id,
                )
            ]

    def _convert_cross_slide_findings(self, result: CrossSlideAuditResult) -> List[Anomaly]:
        """Convertit les findings du CrossSlideAuditor vers le format Anomaly."""
        anomalies = []
        for finding in result.findings:
            pages = finding.get("pages", [])
            context = ",".join(f"page{p}" for p in pages) if pages else result.document_id
            desc = finding.get("description", "Incohérence inter-pages")
            details = finding.get("details", "")
            full_desc = f"{desc} — {details}" if details else desc
            anomalies.append(
                Anomaly(
                    id=self._next_error_id(),
                    category="CROSS_REF",
                    severity="CRITICAL",
                    description=full_desc,
                    context=context,
                    page_number=pages[0] if pages else 0,
                    search_terms=self._extract_cross_slide_terms(finding),
                )
            )
        return anomalies

    @staticmethod
    def _build_full_page_md(page_data: Dict[str, Any]) -> str:
        """Construit le markdown complet d'une page (texte + tables)."""
        full_page_md = page_data.get("content", "")
        for table in page_data.get("tables", []):
            table_md = extract_table_markdown(table.get("content", ""))
            if table_md:
                full_page_md += "\n\n" + table_md
        return full_page_md

    def _convert_maths_errors(self, result: MathsAuditResult) -> List[Anomaly]:
        """
        Convertit les erreurs du MathsAuditor vers le format Anomaly.

        Le MathsAuditor retourne des dicts {"type", "description", "severity"}.
        On les mappe vers le format standardisé des specs.
        """
        page_num = self._page_num_from_context(result.table_id)
        anomalies = []
        for error in result.errors_found:
            severity_map = {
                "high": "CRITICAL",
                "medium": "LOW_CONFIDENCE",
                "low": "LOW_CONFIDENCE",
                "info": "LOW_CONFIDENCE",
            }
            search_terms = []
            ligne = error.get("ligne", "")
            affiche = error.get("affiche")
            # Priorité 1 : nom de la ligne (cible le tableau, pas le texte narratif)
            if ligne:
                search_terms.append(str(ligne))
            # Priorité 2 : valeur affichée (fallback si le nom de ligne n'est pas trouvé)
            if affiche is not None:
                search_terms.append(self._format_search_value(affiche))
            anomalies.append(
                Anomaly(
                    id=self._next_error_id(),
                    category="MATH",
                    severity=severity_map.get(error.get("severity", "high"), "CRITICAL"),
                    description=error.get("description", "Erreur de calcul"),
                    context=result.table_id,
                    page_number=page_num,
                    search_terms=search_terms,
                )
            )

        # Compresser les anomalies n.a. du même tableau en une seule
        na = [
            a
            for a in anomalies
            if "n.a." in a.description.lower() and a.severity == "LOW_CONFIDENCE"
        ]
        if len(na) > 1:
            others = [a for a in anomalies if a not in na]
            merged = Anomaly(
                id=na[0].id,
                category="MATH",
                severity="LOW_CONFIDENCE",
                description=f"{len(na)} valeurs n.a. a verifier manuellement",
                context=result.table_id,
                page_number=page_num,
                search_terms=[],
            )
            anomalies = others + [merged]

        return anomalies

    def _convert_semantic_findings(self, result: SemanticAuditResult) -> List[Anomaly]:
        """
        Convertit les findings du SemanticAuditor vers le format Anomaly.

        Le SemanticAuditor retourne des dicts {"type", "description", "severity"}.
        On les mappe vers le format standardisé des specs.
        """
        severity_map = {
            "high": "CRITICAL",
            "medium": "LOW_CONFIDENCE",
            "info": "LOW_CONFIDENCE",
            "low": "LOW_CONFIDENCE",
        }
        page_num = self._page_num_from_context(result.page_id)
        anomalies = []
        for finding in result.findings:
            anomalies.append(
                Anomaly(
                    id=self._next_error_id(),
                    category="SEMANTIC",
                    severity=severity_map.get(finding.get("severity", "medium"), "HIGH"),
                    description=finding.get("description", "Anomalie sémantique"),
                    context=result.page_id,
                    page_number=page_num,
                    search_terms=finding.get("search_terms", []),
                )
            )
        return anomalies

    # ── Helpers localisation PDF ────────────────────

    @staticmethod
    def _page_num_from_context(context: str) -> int:
        """Extrait le numéro de page depuis un context comme 'page1_table1'."""
        m = re.search(r"page(\d+)", context)
        return int(m.group(1)) if m else 0

    @staticmethod
    def _format_search_value(value) -> str:
        """Formate une valeur numérique pour la recherche PDF (2100.0 → '2100')."""
        if isinstance(value, float) and value == int(value):
            return str(int(value))
        return str(value)

    @staticmethod
    def _extract_cross_slide_terms(finding: dict) -> List[str]:
        """Extrait les noms de KPI depuis un finding cross-slide pour le surlignage."""
        desc = finding.get("description", "")
        kpis = re.findall(
            r"\b(?:EBITDA|EBIT|CA|Revenue|Marge|Résultat|Total|COGS|D&A)\b", desc, re.IGNORECASE
        )
        return list(dict.fromkeys(kpis))[:3]

    # ── Construction du rapport ───────────────────

    def _compile_report(
        self,
        doc_id: str,
        page_results: List[PageAuditResult],
        cross_slide_anomalies: Optional[List[Anomaly]] = None,
    ) -> AuditReport:
        """Assemble le rapport final avec un résumé."""
        cross_slide = cross_slide_anomalies or []

        # Ne pas compter les erreurs système comme des anomalies
        real_page_anomalies = sum(
            1 for p in page_results for a in p.anomalies if a.severity != "SYSTEM_ERROR"
        )
        real_cross_anomalies = [a for a in cross_slide if a.severity != "SYSTEM_ERROR"]
        system_errors = sum(
            1 for p in page_results for a in p.anomalies if a.severity == "SYSTEM_ERROR"
        ) + sum(1 for a in cross_slide if a.severity == "SYSTEM_ERROR")

        total_anomalies = real_page_anomalies + len(real_cross_anomalies)
        pages_flagged = sum(1 for p in page_results if p.status == "FLAGGED")
        pages_clean = sum(1 for p in page_results if p.status == "CLEAN")
        pages_unreadable = sum(1 for p in page_results if p.status == "UNREADABLE")

        summary = {
            "total_pages": len(page_results),
            "total_anomalies": total_anomalies,
            "pages_flagged": pages_flagged,
            "pages_clean": pages_clean,
            "pages_unreadable": pages_unreadable,
            "cross_slide_anomalies": len(real_cross_anomalies),
        }
        if system_errors:
            summary["system_errors"] = system_errors

        return AuditReport(
            document_id=doc_id,
            audit_date=datetime.now().strftime("%Y-%m-%d"),
            pages=page_results,
            cross_slide_anomalies=cross_slide,
            summary=summary,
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
                    anomalies=[
                        Anomaly(
                            id=self._next_error_id(),
                            category="SYSTEM",
                            severity="CRITICAL",
                            description=f"Extraction OCR échouée: {error_msg}",
                            context="document",
                        )
                    ],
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
        """Génère un identifiant unique incrémental (thread-safe)."""
        with self._error_lock:
            self._error_counter += 1
            return f"err_{self._error_counter}"
