"""
Page de test isolé — Agent Maths Auditor

Permet de coller un tableau Markdown directement et de lancer
l'audit mathématique sans passer par l'OCR.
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

from src.agents.maths_auditor import MathsAuditor

st.set_page_config(
    page_title="Maths Auditor — Test",
    page_icon="🧮",
    layout="wide",
)

st.title("🧮 Maths Auditor — Test isolé")
st.markdown("Collez un tableau Markdown pour vérifier les calculs **sans OCR**.")
st.divider()

# ── Input ─────────────────────────────────────────

EXAMPLE = """\
| Ligne                | FY2023 | FY2022 | Var.   |
|----------------------|--------|--------|--------|
| Chiffre d'affaires   | 1 200  | 1 000  | 200    |
| Coût des ventes      | (800)  | (650)  | (150)  |
| Marge brute          | 400    | 350    | 50     |
| Charges opérat.      | (250)  | (220)  | (30)   |
| EBIT                 | 150    | 130    | 20     |
| D&A                  | (40)   | (35)   | (5)    |
| EBITDA               | 190    | 165    | 25     |
"""

table_input = st.text_area(
    "Tableau Markdown",
    value=EXAMPLE,
    height=280,
    placeholder="Collez votre tableau Markdown ici...",
    help="Copiez-collez un tableau au format Markdown (pipes |). Les valeurs entre parenthèses (230) sont traitées comme négatives.",
)

table_id = st.text_input(
    "Identifiant du tableau (optionnel)",
    value="test_table",
    help="Utilisé pour identifier le tableau dans les logs et le rapport.",
)

col_btn, col_info = st.columns([1, 3])
with col_btn:
    run = st.button("🔍 Lancer l'audit Maths", type="primary", use_container_width=True)
with col_info:
    st.caption(
        "L'agent Gemini génère et exécute du code Python pour vérifier les calculs. "
        "Résultat typique : 10–60s."
    )

# ── Audit ─────────────────────────────────────────

if run:
    if not table_input.strip():
        st.warning("Le tableau est vide.")
        st.stop()

    try:
        auditor = MathsAuditor()
    except ValueError as e:
        st.error(f"Configuration manquante : {e}")
        st.info("Vérifiez que `GEMINI_API_KEY` est défini dans votre fichier `.env`.")
        st.stop()

    with st.spinner("Gemini génère et exécute le code de vérification..."):
        t0 = time.time()
        result = auditor.audit_table(table_input, table_id=table_id)
        elapsed = time.time() - t0

    st.divider()

    # ── Résumé ────────────────────────────────────

    hard_errors = [e for e in result.errors_found if e.get("severity") == "high"]
    infos = [e for e in result.errors_found if e.get("severity") == "info"]
    crashes = [e for e in result.errors_found if e.get("type") == "code_execution_error"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Durée", f"{elapsed:.1f}s")
    col2.metric("Erreurs de calcul", len(hard_errors))
    col3.metric("À vérifier manuellement", len(infos))
    col4.metric("Crashes sandbox", len(crashes))

    if crashes:
        st.error("💥 Le code de vérification a crashé — résultats incomplets.")
    elif hard_errors:
        st.warning(f"⚠️ {len(hard_errors)} erreur(s) de calcul détectée(s)")
    else:
        st.success(f"✅ {result.summary}")

    # ── Anomalies ─────────────────────────────────

    if result.errors_found:
        st.subheader("Anomalies détectées")
        for err in result.errors_found:
            severity = err.get("severity", "high")
            err_type = err.get("type", "")

            if err_type == "code_execution_error":
                color = "gray"
                label = "CRASH"
            elif severity == "high":
                color = "red"
                label = "CALCUL ERRONÉ"
            else:
                color = "blue"
                label = "À VÉRIFIER"

            st.markdown(
                f"**:{color}[{label}]** — {err.get('description', '')}"
            )

    # ── Code généré ───────────────────────────────

    st.divider()

    with st.expander("🔬 Code Python généré par Gemini", expanded=False):
        if result.executable_code:
            st.code(result.executable_code, language="python")
        else:
            st.info("Aucun code n'a été généré (Gemini a répondu en texte uniquement).")

    with st.expander("📤 Sortie d'exécution (stdout sandbox)", expanded=False):
        if result.execution_result:
            st.text(result.execution_result)
        else:
            st.info("Aucune sortie d'exécution disponible.")

    with st.expander("📄 Réponse texte brute du modèle", expanded=False):
        st.text(result.raw_response or "(vide)")

    # ── Export JSON ───────────────────────────────

    st.divider()
    export = {
        "table_id": result.table_id,
        "summary": result.summary,
        "errors_found": result.errors_found,
        "elapsed_s": round(elapsed, 2),
    }
    st.download_button(
        label="📥 Télécharger le résultat JSON",
        data=json.dumps(export, indent=2, ensure_ascii=False),
        file_name=f"{table_id}_maths_audit.json",
        mime="application/json",
        use_container_width=True,
    )
