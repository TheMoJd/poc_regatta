"""
Page de test isolé — Agent Semantic Auditor

Permet de coller une page Markdown (texte narratif + tableau)
et de lancer l'audit sémantique sans passer par l'OCR.
"""

import json
import logging
import sys
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
load_dotenv()

from src.agents.semantic_auditor import SemanticAuditor

st.set_page_config(
    page_title="Semantic Auditor — Test",
    page_icon="📝",
    layout="wide",
)

st.title("📝 Semantic Auditor — Test isolé")
st.markdown(
    "Collez une page Markdown complète (texte narratif + tableau) "
    "pour vérifier la **cohérence texte↔tableau** et l'**orthographe**, sans OCR."
)
st.divider()

# ── Input ─────────────────────────────────────────

EXAMPLE = """\
Performance historique – L'EBITDA combiné du Groupe s'élève à 150k€ en FY21 \
en augmentation par rapport aux années précédentes. Le chiffre d'affaires \
atteint 2,896k€ en FY21, porté par les vertures de nouveaux établissements.

La marge brute s'établit à 2,712k€ en FY21, soit 94% du chiffre d'affaires.

| Projet Alpha - P&L combiné |   |   |   |
| --- | --- | --- | --- |
| €k | FY20 | FY21 | Δ21-20 |
| CA | 925 | 2,896 | 213% |
| Autres produits | 197 | 657 | 233% |
| Revenue | 1,122 | 3,553 | 217% |
| Achats | (230) | (874) | 279% |
| COGS | (232) | (841) | 263% |
| Marge brute | 890 | 2,712 | 205% |
| Charges de personnel | (392) | (1,280) | 226% |
| EBIT | 101 | 303 | 198% |
| D&A | (102) | (167) | 64% |
| EBITDA | (1) | 136 | n.a. |
"""

page_input = st.text_area(
    "Page Markdown (texte + tableau)",
    value=EXAMPLE,
    height=380,
    placeholder="Collez le contenu Markdown d'une page ici (texte narratif + tableau)...",
    help="Le texte narratif doit précéder ou suivre le tableau. "
    "L'agent vérifie que les chiffres cités dans le texte correspondent au tableau.",
)

page_id = st.text_input(
    "Identifiant de la page (optionnel)",
    value="test_page",
    help="Utilisé pour identifier la page dans les logs et le rapport.",
)

col_btn, col_info = st.columns([1, 3])
with col_btn:
    run = st.button(
        "🔍 Lancer l'audit Sémantique", type="primary", use_container_width=True
    )
with col_info:
    st.caption(
        "L'agent Gemini analyse la cohérence entre le texte narratif et les tableaux, "
        "puis détecte les fautes d'orthographe. Résultat typique : 5–20s."
    )

# ── Audit ─────────────────────────────────────────

if run:
    if not page_input.strip():
        st.warning("La page est vide.")
        st.stop()

    try:
        auditor = SemanticAuditor()
    except ValueError as e:
        st.error(f"Configuration manquante : {e}")
        st.info("Vérifiez que `GEMINI_API_KEY` est défini dans votre fichier `.env`.")
        st.stop()

    with st.spinner("Gemini analyse la cohérence et l'orthographe..."):
        t0 = time.time()
        result = auditor.audit_page(page_input, page_id=page_id)
        elapsed = time.time() - t0

    st.divider()

    # ── Résumé ────────────────────────────────────

    coherence_errors = [f for f in result.findings if f["type"] == "coherence_error"]
    unverifiable = [f for f in result.findings if f["type"] == "coherence_unverifiable"]
    spelling = [f for f in result.findings if f["type"] == "spelling_error"]
    parse_errors = [f for f in result.findings if f["type"] == "parse_error"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Durée", f"{elapsed:.1f}s")
    col2.metric("Incohérences", len(coherence_errors))
    col3.metric("Non vérifiables", len(unverifiable))
    col4.metric("Fautes d'orthographe", len(spelling))

    if parse_errors:
        st.error("💥 La réponse Gemini n'a pas pu être parsée — résultats incomplets.")
    elif coherence_errors:
        st.warning(
            f"⚠️ {len(coherence_errors)} incohérence(s) texte↔tableau détectée(s)"
        )
    elif not result.findings:
        st.success("✅ Aucune anomalie détectée — page cohérente.")
    else:
        st.success(f"✅ {result.summary}")

    # ── Anomalies ─────────────────────────────────

    if result.findings:
        st.subheader("Anomalies détectées")
        for finding in result.findings:
            severity = finding.get("severity", "high")
            f_type = finding.get("type", "")

            if f_type == "parse_error":
                color = "gray"
                label = "ERREUR PARSE"
            elif f_type == "coherence_error":
                color = "red"
                label = "INCOHÉRENCE"
            elif f_type == "spelling_error":
                color = "orange"
                label = "ORTHOGRAPHE"
            elif f_type == "coherence_unverifiable":
                color = "blue"
                label = "NON VÉRIFIABLE"
            else:
                color = "gray"
                label = severity.upper()

            st.markdown(
                f"**:{color}[{label}]** — {finding.get('description', '')}"
            )

    # ── Réponse brute ────────────────────────────

    st.divider()

    with st.expander("📄 Réponse JSON brute du modèle", expanded=False):
        if result.raw_response:
            try:
                formatted = json.dumps(
                    json.loads(result.raw_response), indent=2, ensure_ascii=False
                )
                st.code(formatted, language="json")
            except (json.JSONDecodeError, TypeError):
                st.text(result.raw_response)
        else:
            st.info("Aucune réponse disponible.")

    # ── Export JSON ───────────────────────────────

    st.divider()
    export = {
        "page_id": result.page_id,
        "summary": result.summary,
        "findings": result.findings,
        "elapsed_s": round(elapsed, 2),
    }
    st.download_button(
        label="📥 Télécharger le résultat JSON",
        data=json.dumps(export, indent=2, ensure_ascii=False),
        file_name=f"{page_id}_semantic_audit.json",
        mime="application/json",
        use_container_width=True,
    )
