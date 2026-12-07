"""
Financial Audit POC - Streamlit Application

Upload PDF → OCR + Audit en une seule étape.
"""

import json
import logging
import sys
import time
from pathlib import Path

import streamlit as st

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv

from src.core.orchestrator import AuditOrchestrator
from src.core.pdf_annotator import PDFAnnotator
from src.extractors.mistral_client import MistralOCRClient

load_dotenv()

# ── Page config ──────────────────────────────────

st.set_page_config(
    page_title="Financial Audit",
    page_icon="🛡️",
    layout="wide",
)

# ── Custom CSS ───────────────────────────────────

st.markdown(
    """
<style>
    .block-container { padding-top: 2rem; }
    div[data-testid="stMetric"] {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 12px 16px;
    }
    div[data-testid="stMetric"] label { font-size: 0.85rem; }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] { font-size: 1.6rem; }
</style>
""",
    unsafe_allow_html=True,
)

# ── Header ───────────────────────────────────────

st.title("🛡️ Financial Audit")
st.caption("Extraction OCR + Audit automatise de documents financiers")

# ── Sidebar ──────────────────────────────────────

with st.sidebar:
    st.header("Configuration")
    with st.expander("Options avancees", expanded=False):
        table_format = st.selectbox(
            "Format des tableaux",
            options=["markdown", "html", None],
            index=0,
        )
        include_images = st.checkbox("Detection d'images", value=True)
        preprocess_ocr = st.checkbox(
            "Pretraitement contraste (N&B)",
            value=False,
            help="Convertit chaque page en niveaux de gris + contraste eleve "
            "avant l'OCR. Utile pour les PDFs avec fonds colores.",
        )
    st.divider()
    st.markdown(
        "**Pipeline**\n"
        "1. OCR — Mistral API\n"
        "2. Maths — Gemini (code execution)\n"
        "3. Semantique — Gemini (texte/chiffres)\n"
        "4. Cross-slide — Gemini (inter-pages)\n"
    )
    st.caption("Financial Audit POC v1.0")

# ── Upload ───────────────────────────────────────

uploaded_file = st.file_uploader(
    "Uploadez un PDF financier",
    type=["pdf"],
    help="Formats supportes : PDF uniquement",
)

# ══════════════════════════════════════════════════
# AUDIT COMPLET (OCR + Agents en 1 etape)
# ══════════════════════════════════════════════════

if uploaded_file:
    file_size_kb = uploaded_file.size / 1024
    st.info(f"**{uploaded_file.name}** — {file_size_kb:.1f} KB")

    if st.button("Lancer l'audit complet", type="primary", use_container_width=True):
        try:
            file_bytes = uploaded_file.read()

            with st.status("Audit en cours...", expanded=True) as status:
                # ── Phase 1: OCR ──
                st.write("**Phase 1/2** — Extraction OCR (Mistral API)...")
                client = MistralOCRClient()
                t0 = time.time()
                extraction = client.extract_from_bytes(
                    file_bytes=file_bytes,
                    filename=uploaded_file.name,
                    table_format=table_format,
                    include_images=include_images,
                    preprocess=preprocess_ocr,
                )
                elapsed_ocr = time.time() - t0

                if extraction["status"] == "error":
                    st.error(f"Erreur OCR : {extraction.get('error')}")
                    status.update(label="Erreur OCR", state="error")
                    st.stop()

                n_pages = extraction["metadata"].get("total_pages", 0)
                st.write(f"OCR termine — **{n_pages} pages** en {elapsed_ocr:.1f}s")

                # ── Phase 2: Audit ──
                st.write("**Phase 2/2** — Audit multi-agents (Gemini)...")
                orchestrator = AuditOrchestrator(preprocess_ocr=preprocess_ocr)
                doc_id = Path(uploaded_file.name).stem

                t1 = time.time()
                report = orchestrator.audit_extraction(extraction, doc_id)
                elapsed_audit = time.time() - t1

                elapsed_total = elapsed_ocr + elapsed_audit
                st.write(f"Audit termine en {elapsed_audit:.1f}s")
                status.update(
                    label=f"Audit complet — {elapsed_total:.1f}s",
                    state="complete",
                )

            # Generer le PDF annote
            annotated_pdf = PDFAnnotator().annotate(file_bytes, report)

            # Stocker en session
            st.session_state["extraction_result"] = extraction
            st.session_state["audit_report"] = report
            st.session_state["elapsed_ocr"] = elapsed_ocr
            st.session_state["elapsed_audit"] = elapsed_audit
            st.session_state["filename"] = uploaded_file.name
            st.session_state["annotated_pdf"] = annotated_pdf

        except ValueError as e:
            st.error(f"Erreur de configuration : {e}")
            st.info(
                "Verifiez que MISTRAL_API_KEY et GEMINI_API_KEY sont definis dans votre fichier .env"
            )
        except Exception as e:
            st.error(f"Erreur : {e}")

    # ══════════════════════════════════════════════
    # AFFICHAGE DES RESULTATS
    # ══════════════════════════════════════════════

    if "audit_report" in st.session_state:
        report = st.session_state["audit_report"]
        extraction = st.session_state["extraction_result"]
        filename = st.session_state["filename"]
        elapsed_ocr = st.session_state.get("elapsed_ocr", 0)
        elapsed_audit = st.session_state.get("elapsed_audit", 0)

        st.divider()

        # ── Metriques ──
        summary = report.summary
        total_anomalies = summary.get("total_anomalies", 0)
        cross_count = summary.get("cross_slide_anomalies", 0)

        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Pages", summary.get("total_pages", 0))
        col2.metric("Anomalies", total_anomalies)
        col3.metric("Pages OK", summary.get("pages_clean", 0))
        col4.metric("Pages alertes", summary.get("pages_flagged", 0))
        col5.metric("Cross-slide", cross_count)

        # Banniere globale
        elapsed_total = elapsed_ocr + elapsed_audit
        system_errors = summary.get("system_errors", 0)
        if total_anomalies == 0 and system_errors == 0:
            st.success(f"Aucune anomalie detectee — Audit complet en {elapsed_total:.1f}s")
        elif total_anomalies == 0 and system_errors > 0:
            st.info(
                f"Aucune anomalie detectee — {system_errors} agent(s) temporairement indisponible(s) (surcharge API). Relancez l'audit pour completer les verifications."
            )
        else:
            msg = (
                f"{total_anomalies} anomalie(s) detectee(s) — Audit complet en {elapsed_total:.1f}s"
            )
            if system_errors > 0:
                msg += f" ({system_errors} agent(s) indisponible(s))"
            st.warning(msg)

        # ── Cross-slide (toujours visible) ──
        st.divider()
        st.subheader("Coherence inter-pages")

        if hasattr(report, "cross_slide_anomalies") and report.cross_slide_anomalies:
            for anomaly in report.cross_slide_anomalies:
                with st.container(border=True):
                    if anomaly.severity == "SYSTEM_ERROR":
                        st.info(anomaly.description)
                    else:
                        # Parser pages depuis le context (format: "page1,page3")
                        pages_display = anomaly.context.replace("page", "p.")

                        # Separer description et details (format: "desc (pages X) — details")
                        desc = anomaly.description
                        main_desc = desc
                        details = ""
                        if " — " in desc:
                            parts = desc.split(" — ", 1)
                            main_desc = parts[0]
                            details = parts[1]

                        is_error = anomaly.severity == "CRITICAL"
                        color = "red" if is_error else "orange"
                        label = "Erreur" if is_error else "A verifier"
                        st.markdown(f"**:{color}[{label}]** · `{pages_display}`")
                        st.markdown(main_desc)
                        if details:
                            st.caption(details)
        else:
            st.success("Aucune incoherence detectee entre les pages")

        # ── Resultats par page ──
        st.divider()
        st.subheader("Resultats par page")

        for page_result in report.pages:
            icon = {
                "CLEAN": "✅",
                "FLAGGED": "⚠️",
                "UNREADABLE": "❌",
            }.get(page_result.status, "?")
            n = len(page_result.anomalies)
            label = f"{icon} Page {page_result.page_number}"
            if n > 0:
                label += f" — {n} anomalie(s)"

            with st.expander(label, expanded=(page_result.status == "FLAGGED")):
                if not page_result.anomalies:
                    st.success("Aucune anomalie")
                else:
                    for anomaly in page_result.anomalies:
                        with st.container(border=True):
                            if anomaly.severity == "SYSTEM_ERROR":
                                st.info(anomaly.description)
                            else:
                                is_error = anomaly.severity == "CRITICAL"
                                color = "red" if is_error else "orange"
                                label = "Erreur" if is_error else "A verifier"
                                st.markdown(f"**:{color}[{label}]**")
                                st.markdown(anomaly.description)

        # ── Donnees brutes OCR (debug) ──
        with st.expander("Donnees brutes OCR", expanded=False):
            for page in extraction["pages"]:
                st.markdown(f"**Page {page['page_number']}**")
                if page.get("content"):
                    st.code(page["content"], language="markdown")
                if page.get("tables"):
                    for table in page["tables"]:
                        st.markdown(f"*Tableau `{table.get('table_id', '')}`*")
                        st.code(table["content"], language="markdown")
                st.divider()

        # ── Export ──
        st.divider()
        col_dl1, col_dl2, col_dl3 = st.columns(3)
        with col_dl1:
            if "annotated_pdf" in st.session_state:
                st.download_button(
                    "PDF Annote",
                    data=st.session_state["annotated_pdf"],
                    file_name=f"{Path(filename).stem}_audit.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
        with col_dl2:
            report_json = json.dumps(report.to_dict(), indent=2, ensure_ascii=False)
            st.download_button(
                "Rapport d'audit (JSON)",
                data=report_json,
                file_name=f"{Path(filename).stem}_audit.json",
                mime="application/json",
                use_container_width=True,
            )
        with col_dl3:

            def _page_to_md(p):
                md = f"## Page {p['page_number']}\n\n{p.get('content', '')}"
                for table in p.get("tables", []):
                    table_content = (
                        table.get("content", "") if isinstance(table, dict) else str(table)
                    )
                    if table_content:
                        md += f"\n\n{table_content}"
                return md

            ocr_md = "\n\n---\n\n".join(_page_to_md(p) for p in extraction["pages"])
            st.download_button(
                "Extraction OCR (Markdown)",
                data=ocr_md,
                file_name=f"{Path(filename).stem}_ocr.md",
                mime="text/markdown",
                use_container_width=True,
            )

else:
    st.info("Uploadez un fichier PDF pour commencer")

    with st.expander("Comment ca marche ?"):
        st.markdown("""
        1. **Upload** — Selectionnez un PDF financier
        2. **Un clic** — Tout le pipeline se lance automatiquement :
           - Extraction OCR (Mistral API)
           - Audit mathematique (Gemini — code execution)
           - Audit semantique (Gemini — coherence texte/chiffres)
           - Audit cross-slide (Gemini — coherence inter-pages)
        3. **Resultats** — Rapport d'audit avec anomalies detectees
        """)
