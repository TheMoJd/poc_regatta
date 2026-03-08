"""
Financial Audit POC - Streamlit Application

Phase 1 : Extraction OCR via Mistral API
Phase 2 : Audit via MathsAuditor + SemanticAuditor (Gemini)
"""

import logging
import streamlit as st
import sys
import os
import time
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

# Add project root to path for src.* imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from src.extractors.mistral_client import MistralOCRClient
from src.core.orchestrator import AuditOrchestrator

load_dotenv()

# ── Page config ──────────────────────────────────

st.set_page_config(
    page_title="Financial Audit POC",
    page_icon="🛡️",
    layout="wide",
)

st.title("🛡️ Financial Audit POC")
st.markdown("**Extraction OCR + Audit automatisé de documents financiers**")
st.divider()

# ── Sidebar ──────────────────────────────────────

with st.sidebar:
    st.header("Configuration")
    table_format = st.selectbox(
        "Format des tableaux",
        options=["markdown", "html", None],
        index=0,
        help="Format de sortie pour les tableaux extraits",
    )
    include_images = st.checkbox("Inclure les images", value=False)
    preprocess_ocr = st.checkbox(
        "Prétraitement contraste (N&B)",
        value=False,
        help="Convertit chaque page en niveaux de gris + contraste élevé "
             "avant l'OCR. Utile pour les PDFs avec fonds colorés/gris.",
    )
    st.divider()
    st.caption("POC Financial Audit — Extraction + Audit")

# ── Upload ───────────────────────────────────────

uploaded_file = st.file_uploader(
    "📄 Uploadez un PDF financier",
    type=["pdf"],
    help="Formats supportés : PDF uniquement",
)

# ══════════════════════════════════════════════════
# PHASE 1 : Extraction OCR
# ══════════════════════════════════════════════════

if uploaded_file:
    st.success(f"Fichier chargé : **{uploaded_file.name}** ({uploaded_file.size / 1024:.1f} KB)")

    if st.button("🚀 Lancer l'extraction OCR", type="primary", use_container_width=True):
        try:
            with st.spinner("Initialisation du client Mistral OCR..."):
                client = MistralOCRClient()

            with st.spinner("Extraction en cours..."):
                t0 = time.time()
                result = client.extract_from_bytes(
                    file_bytes=uploaded_file.read(),
                    filename=uploaded_file.name,
                    table_format=table_format,
                    include_images=include_images,
                    preprocess=preprocess_ocr,
                )
                elapsed_ocr = time.time() - t0

            st.session_state["extraction_result"] = result
            st.session_state["elapsed_ocr"] = elapsed_ocr
            st.session_state["filename"] = uploaded_file.name
            st.session_state.pop("audit_report", None)

        except ValueError as e:
            st.error(f"Erreur de configuration : {e}")
        except Exception as e:
            st.error(f"Erreur lors de l'extraction : {e}")

# ── Affichage extraction ─────────────────────────

if "extraction_result" in st.session_state:
    result = st.session_state["extraction_result"]
    filename = st.session_state["filename"]

    st.divider()

    if result["status"] == "error":
        st.error(f"Erreur OCR : {result.get('error', 'Erreur inconnue')}")
    else:
        elapsed_ocr = st.session_state.get("elapsed_ocr")
        if elapsed_ocr is not None:
            st.success(f"Extraction terminée en **{elapsed_ocr:.1f}s**")

        # Metrics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Pages", result["metadata"].get("total_pages", 0))
        with col2:
            st.metric("Tableaux", len(result.get("tables", [])))
        with col3:
            st.metric("Images", len(result.get("images", [])))

        st.divider()

        # Pages content
        st.header("📊 Contenu extrait")
        for page in result["pages"]:
            with st.expander(
                f"📄 Page {page['page_number']}",
                expanded=(page["page_number"] == 1),
            ):
                if page.get("content"):
                    st.markdown("**Texte :**")
                    st.markdown(page["content"])
                else:
                    st.info("Aucun texte narratif sur cette page")

                if page.get("tables"):
                    st.markdown("---")
                    st.markdown(f"**Tableaux ({len(page['tables'])}) :**")
                    for table in page["tables"]:
                        st.code(table["content"], language="markdown")

        # ══════════════════════════════════════════
        # PHASE 2 : Audit
        # ══════════════════════════════════════════

        st.divider()
        st.header("🔍 Audit automatisé")

        if st.button(
            "🔍 Lancer l'audit (Maths + Sémantique + Cross-slide)",
            type="primary",
            use_container_width=True,
        ):
            try:
                orchestrator = AuditOrchestrator(preprocess_ocr=preprocess_ocr)
                doc_id = Path(filename).stem
                total_pages = len(result["pages"])

                progress_bar = st.progress(0, text="Initialisation de l'audit...")
                status_text = st.empty()

                def on_page(current, total):
                    progress_bar.progress(
                        current / total,
                        text=f"Audit en cours — page {current}/{total}",
                    )
                    status_text.info(
                        f"Page {current}/{total} — MathsAuditor + SemanticAuditor + CrossSlide..."
                    )

                t0 = time.time()
                report = orchestrator.audit_extraction(result, doc_id, page_callback=on_page)
                elapsed_audit = time.time() - t0

                progress_bar.progress(1.0, text=f"Audit terminé en {elapsed_audit:.1f}s")
                status_text.empty()

                st.session_state["audit_report"] = report
                st.session_state["elapsed_audit"] = elapsed_audit

            except ValueError as e:
                st.error(f"Erreur de configuration : {e}")
                st.info("Vérifiez que GEMINI_API_KEY est défini dans votre fichier .env")
            except Exception as e:
                st.error(f"Erreur lors de l'audit : {e}")

        # ── Affichage rapport d'audit ─────────────

        if "audit_report" in st.session_state:
            report = st.session_state["audit_report"]

            elapsed_audit = st.session_state.get("elapsed_audit")
            st.success(
                f"Audit terminé en **{elapsed_audit:.1f}s**" if elapsed_audit else "Audit terminé"
            )
            st.divider()
            st.subheader("📋 Rapport d'audit")

            # Summary metrics
            summary = report.summary
            col1, col2, col3, col4, col5 = st.columns(5)
            with col1:
                st.metric("Pages auditées", summary.get("total_pages", 0))
            with col2:
                st.metric("Anomalies", summary.get("total_anomalies", 0))
            with col3:
                st.metric("Pages FLAGGED", summary.get("pages_flagged", 0))
            with col4:
                st.metric("Pages CLEAN", summary.get("pages_clean", 0))
            with col5:
                st.metric("Cross-slide", summary.get("cross_slide_anomalies", 0))

            # Global status
            total_anomalies = summary.get("total_anomalies", 0)
            if total_anomalies == 0:
                st.success("✅ Aucune anomalie détectée")
            else:
                st.warning(f"⚠️ {total_anomalies} anomalie(s) détectée(s)")

            # Per-page details
            for page_result in report.pages:
                status_icon = {
                    "CLEAN": "✅",
                    "FLAGGED": "⚠️",
                    "UNREADABLE": "❌",
                }.get(page_result.status, "❓")

                with st.expander(
                    f"{status_icon} Page {page_result.page_number} — {page_result.status} "
                    f"({len(page_result.anomalies)} anomalie(s))",
                    expanded=(page_result.status == "FLAGGED"),
                ):
                    if not page_result.anomalies:
                        st.success("Aucune anomalie sur cette page")
                    else:
                        for anomaly in page_result.anomalies:
                            severity = anomaly.severity
                            color = {
                                "CRITICAL": "red",
                                "HIGH": "orange",
                                "LOW_CONFIDENCE": "blue",
                                "UNREADABLE": "gray",
                            }.get(severity, "gray")

                            st.markdown(
                                f"**:{color}[{severity}]** · "
                                f"`{anomaly.category}` · "
                                f"{anomaly.description}"
                            )

            # Cross-slide anomalies
            if hasattr(report, 'cross_slide_anomalies') and report.cross_slide_anomalies:
                st.divider()
                st.subheader("🔗 Cohérence inter-pages")
                for anomaly in report.cross_slide_anomalies:
                    severity = anomaly.severity
                    color = {
                        "CRITICAL": "red",
                        "HIGH": "orange",
                        "LOW_CONFIDENCE": "blue",
                        "UNREADABLE": "gray",
                    }.get(severity, "orange")
                    st.markdown(
                        f"**:{color}[CROSS-REF]** · {anomaly.description}"
                    )

            # JSON download
            st.divider()
            import json
            report_json = json.dumps(report.to_dict(), indent=2, ensure_ascii=False)
            st.download_button(
                label="📥 Télécharger le rapport JSON",
                data=report_json,
                file_name=f"{Path(filename).stem}_audit_report.json",
                mime="application/json",
                use_container_width=True,
            )

else:
    st.info("👆 Uploadez un fichier PDF pour commencer")

    with st.expander("ℹ️ Comment ça marche ?"):
        st.markdown("""
        1. **Upload** — Sélectionnez un PDF financier (P&L, Bilan, etc.)
        2. **Extraction** — L'API Mistral OCR analyse le document
        3. **Audit** — Les agents Gemini vérifient les calculs et la cohérence
        4. **Résultats** — Le rapport d'audit est affiché avec les anomalies

        **Pipeline :**
        - Extraction OCR : Mistral API ✅
        - Audit mathématique : Gemini Pro (code execution) ✅
        - Audit sémantique : Gemini Flash Lite (texte↔tableau + orthographe) ✅
        - Audit cross-slide : Gemini Pro (cohérence inter-pages) ✅
        - Orchestration : Python parallèle (ThreadPoolExecutor) ✅
        """)
